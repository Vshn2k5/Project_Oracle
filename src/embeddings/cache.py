"""
Persistent Embedding Cache for Project Oracle (Part B9).

Provides deterministic, corruption-checked disk caching in front of the
CPU-based all-MiniLM-L6-v2 embedder (processing reuse & recovery only; all
similarity search continues strictly via Neo4j AuraDB's vector index).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import struct
import tempfile
from typing import Any, Sequence

from src.embeddings.embedder import EmbeddingModel

logger = logging.getLogger(__name__)

EMBEDDING_PREPROCESSING_VERSION = "embedder-window-mean-1.0"


def normalize_embedding_input(text: str) -> str:
    """Normalize line endings and repeated inline spaces deterministically for cache keys."""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    return cleaned.strip()


def _detect_model_revision(embedder: EmbeddingModel) -> str:
    inner_model = getattr(embedder, "_model", None)
    cfg = getattr(inner_model, "_model_config", None) or {}
    if isinstance(cfg, dict) and cfg.get("_commit_hash"):
        return str(cfg["_commit_hash"])
    model_card = getattr(inner_model, "model_card_data", None)
    rev = getattr(model_card, "base_model_revision", None)
    if rev:
        return str(rev)
    return "local_or_unpinned"


@dataclass(frozen=True, slots=True)
class EmbeddingCacheConfigKey:
    model_name: str
    model_revision: str
    dimension: int
    normalize_embeddings: bool
    long_text_strategy: str
    max_seq_length: int | None
    preprocessing_version: str = EMBEDDING_PREPROCESSING_VERSION

    @classmethod
    def from_embedder(cls, embedder: EmbeddingModel) -> "EmbeddingCacheConfigKey":
        return cls(
            model_name=str(getattr(embedder, "model_name", type(embedder).__name__)),
            model_revision=_detect_model_revision(embedder),
            dimension=int(embedder.dimension),
            normalize_embeddings=bool(getattr(embedder, "normalize_embeddings", True)),
            long_text_strategy=str(getattr(embedder, "_long_text_strategy", "window_mean")),
            max_seq_length=getattr(embedder, "max_seq_length", None),
        )


def _hash_vector_f32(vec: Sequence[float]) -> str:
    packed = struct.pack(f"<{len(vec)}d", *(float(x) for x in vec))
    return hashlib.sha256(packed).hexdigest()


class PersistentEmbeddingCache:
    """Atomic, strictly validated on-disk embedding vector cache."""

    def __init__(self, cache_dir: Path | str) -> None:
        self.cache_dir = Path(cache_dir)

    @staticmethod
    def build_key(text: str, config: EmbeddingCacheConfigKey) -> str:
        norm = normalize_embedding_input(text)
        text_sha = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        payload = json.dumps(
            {"text_sha256": text_sha, **asdict(config)},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _path_for_key(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json"

    def get(self, text: str, config: EmbeddingCacheConfigKey) -> list[float] | None:
        key = self.build_key(text, config)
        path = self._path_for_key(key)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logger.warning("Corrupted embedding cache JSON at %s; ignoring.", path)
            return None

        if not isinstance(payload, dict) or payload.get("cache_key") != key:
            return None
        if payload.get("config") != asdict(config):
            return None

        vec = payload.get("vector")
        if not isinstance(vec, list) or len(vec) != config.dimension:
            return None
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) for v in vec):
            return None

        floats = [float(v) for v in vec]
        if payload.get("vector_sha256") != _hash_vector_f32(floats):
            logger.warning("Embedding cache checksum mismatch at %s; ignoring.", path)
            return None

        norm = math.sqrt(sum(v * v for v in floats))
        if not math.isfinite(norm) or norm == 0.0:
            return None
        if config.normalize_embeddings and abs(norm - 1.0) > 1e-3:
            return None
        return floats

    def put(self, text: str, config: EmbeddingCacheConfigKey, vector: Sequence[float]) -> bool:
        if len(vector) != config.dimension:
            return False
        floats = [float(v) for v in vector]
        if any(not math.isfinite(v) for v in floats):
            return False
        norm = math.sqrt(sum(v * v for v in floats))
        if not math.isfinite(norm) or norm == 0.0:
            return False
        if config.normalize_embeddings and abs(norm - 1.0) > 1e-3:
            return False

        key = self.build_key(text, config)
        payload = {
            "cache_version": "oracle-embedding-cache-1.0",
            "cache_key": key,
            "config": asdict(config),
            "vector_sha256": _hash_vector_f32(floats),
            "vector": floats,
        }
        path = self._path_for_key(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(payload, separators=(",", ":"))
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(serialized)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        return True


class CachedEmbeddingModel(EmbeddingModel):
    """Drop-in EmbeddingModel decorator backed by PersistentEmbeddingCache."""

    def __init__(
        self,
        inner: EmbeddingModel,
        cache_dir: Path | str,
    ) -> None:
        self._inner = inner
        self._cache = PersistentEmbeddingCache(cache_dir)
        self._config_key = EmbeddingCacheConfigKey.from_embedder(inner)
        self.cache_hits = 0
        self.cache_misses = 0

    @property
    def dimension(self) -> int:
        return self._inner.dimension

    @property
    def last_windowing_events(self) -> Any:
        return getattr(self._inner, "last_windowing_events", ())

    @property
    def config_key(self) -> EmbeddingCacheConfigKey:
        return self._config_key

    def embed_text(self, text: str) -> list[float]:
        cached = self._cache.get(text, self._config_key)
        if cached is not None:
            self.cache_hits += 1
            return cached
        self.cache_misses += 1
        vec = self._inner.embed_text(text)
        self._cache.put(text, self._config_key, vec)
        return vec

    def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        results: list[list[float] | None] = [None] * len(texts)
        miss_indices: list[int] = []
        miss_texts: list[str] = []

        for idx, text in enumerate(texts):
            cached = self._cache.get(text, self._config_key)
            if cached is not None:
                results[idx] = cached
                self.cache_hits += 1
            else:
                self.cache_misses += 1
                miss_indices.append(idx)
                miss_texts.append(text)

        if miss_texts:
            computed = self._inner.embed_batch(miss_texts)
            for idx, txt, vec in zip(miss_indices, miss_texts, computed):
                self._cache.put(txt, self._config_key, vec)
                results[idx] = vec

        return [r for r in results if r is not None]
