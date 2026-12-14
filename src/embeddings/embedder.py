"""
Embedding Abstraction.

Provides a unified, CPU-safe interface for embedding generation with
strict input validation, finite-value/dimension checks, optional L2
normalization, and provenance-preserving token-window pooling so inputs
exceeding the model's maximum sequence length are never silently truncated.
"""

import abc
from dataclasses import dataclass
import inspect
import logging
import math
import re
from typing import Any, Sequence

import numpy as np

from src.config.settings import Settings
from src.models.document import DocumentChunk, EmbeddedChunk

logger = logging.getLogger(__name__)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


class EmbeddingError(RuntimeError):
    """Raised when embedding initialization or generation fails."""


@dataclass(frozen=True, slots=True)
class EmbeddingWindowEvent:
    """Telemetry recorded whenever an input exceeds the model token limit."""

    input_index: int
    original_token_count: int
    max_seq_length: int
    window_count: int
    strategy: str


class EmbeddingModel(abc.ABC):
    """Abstract interface for text embedding."""

    @property
    @abc.abstractmethod
    def dimension(self) -> int:
        """The output dimension of the embeddings."""
        pass

    @abc.abstractmethod
    def embed_text(self, text: str) -> list[float]:
        """Embed a single string."""
        pass

    @abc.abstractmethod
    def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of strings."""
        pass

    def embed_chunks(self, chunks: Sequence[DocumentChunk]) -> list[EmbeddedChunk]:
        """Convenience method to embed a batch of DocumentChunks."""
        if not chunks:
            return []

        texts = [c.text for c in chunks]
        embeddings = self.embed_batch(texts)

        return [
            EmbeddedChunk(chunk=chunk, embedding=tuple(emb))
            for chunk, emb in zip(chunks, embeddings)
        ]


def _call_with_supported_kwargs(fn: Any, *args: Any, **kwargs: Any) -> Any:
    """Pass only keyword arguments accepted by ``fn`` (preserving test-stub compatibility)."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return fn(*args, **kwargs)

    params = sig.parameters
    accepts_var_kw = any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
    )
    if accepts_var_kw:
        return fn(*args, **kwargs)

    filtered = {k: v for k, v in kwargs.items() if k in params}
    return fn(*args, **filtered)


class SentenceTransformerEmbedder(EmbeddingModel):
    """Local CPU-capable embedding implementation using sentence-transformers."""

    VALID_LONG_TEXT_STRATEGIES = frozenset({"window_mean", "raise"})

    def __init__(
        self,
        model_name: str,
        expected_dimension: int,
        *,
        device: str = "cpu",
        normalize_embeddings: bool = True,
        batch_size: int = 32,
        long_text_strategy: str = "window_mean",
        local_files_only: bool = False,
    ) -> None:
        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("model_name must be a non-empty string.")
        if expected_dimension <= 0:
            raise ValueError(
                f"expected_dimension must be positive, got {expected_dimension}."
            )
        if not isinstance(device, str) or not device.strip():
            raise ValueError("device must be a non-empty string.")
        if batch_size <= 0:
            raise ValueError(f"batch_size must be positive, got {batch_size}.")
        if long_text_strategy not in self.VALID_LONG_TEXT_STRATEGIES:
            raise ValueError(
                f"Unsupported long_text_strategy {long_text_strategy!r}; "
                f"expected one of {sorted(self.VALID_LONG_TEXT_STRATEGIES)}."
            )

        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required. "
                "Install it with `pip install sentence-transformers`."
            ) from exc

        cleaned_name = model_name.strip()
        cleaned_device = device.strip()
        logger.info(
            "Loading embedding model '%s' on device '%s'.",
            cleaned_name,
            cleaned_device,
        )

        init_kwargs: dict[str, Any] = {"device": cleaned_device}
        if local_files_only:
            init_kwargs["local_files_only"] = True

        try:
            self._model = _call_with_supported_kwargs(
                SentenceTransformer,
                cleaned_name,
                **init_kwargs,
            )
        except Exception as exc:
            logger.error(
                "Failed to initialize embedding model '%s' on device '%s': %s",
                cleaned_name,
                cleaned_device,
                exc,
            )
            raise EmbeddingError(
                f"Failed to initialize embedding model '{cleaned_name}' "
                f"on device '{cleaned_device}'."
            ) from exc

        actual_dim = self._resolve_model_dimension(self._model)
        if actual_dim != expected_dimension:
            raise ValueError(
                f"Configured embedding dimension ({expected_dimension}) does not "
                f"match the actual model dimension ({actual_dim})."
            )

        self._model_name = cleaned_name
        self._dimension = expected_dimension
        self._device = cleaned_device
        self._normalize_embeddings = bool(normalize_embeddings)
        self._batch_size = int(batch_size)
        self._long_text_strategy = long_text_strategy
        self._last_windowing_events: tuple[EmbeddingWindowEvent, ...] = ()

    @staticmethod
    def _resolve_model_dimension(model: Any) -> int | None:
        """Read output dimension without triggering sentence-transformers v6 deprecation warnings."""
        if hasattr(model, "get_embedding_dimension"):
            return model.get_embedding_dimension()
        if hasattr(model, "get_sentence_embedding_dimension"):
            return model.get_sentence_embedding_dimension()
        return None

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def device(self) -> str:
        return self._device

    @property
    def normalize_embeddings(self) -> bool:
        return self._normalize_embeddings

    @property
    def max_seq_length(self) -> int | None:
        raw = getattr(self._model, "max_seq_length", None)
        if isinstance(raw, int) and raw > 2:
            return raw
        return None

    @property
    def last_windowing_events(self) -> tuple[EmbeddingWindowEvent, ...]:
        """Windowing/overflow telemetry recorded during the most recent encode call."""
        return self._last_windowing_events

    @staticmethod
    def _validate_text(text: Any, *, index: int | None = None) -> str:
        prefix = f"Input text at index {index}" if index is not None else "Input text"
        if not isinstance(text, str):
            raise ValueError(f"{prefix} must be a string, got {type(text).__name__}.")
        if not text.strip():
            raise ValueError(f"{prefix} cannot be empty or whitespace-only.")
        return text

    def _count_tokens(self, text: str) -> int | None:
        tokenizer = getattr(self._model, "tokenizer", None)
        if tokenizer is None:
            return None
        try:
            if callable(tokenizer) and not isinstance(tokenizer, type):
                encoded = _call_with_supported_kwargs(
                    tokenizer,
                    text,
                    add_special_tokens=True,
                    truncation=False,
                    verbose=False,
                )
                if isinstance(encoded, dict) and "input_ids" in encoded:
                    return len(encoded["input_ids"])
            if hasattr(tokenizer, "encode"):
                ids = _call_with_supported_kwargs(
                    tokenizer.encode,
                    text,
                    add_special_tokens=True,
                    truncation=False,
                )
                return len(ids)
        except Exception:
            return None
        return None

    def _split_oversized_text(
        self,
        text: str,
        max_tokens: int,
    ) -> list[tuple[str, int]]:
        """
        Split text along sentence boundaries (falling back to word boundaries)
        so every sub-window fits strictly within ``max_tokens``.

        Returns ``[(window_text, token_count), ...]``.
        """
        sentences = [
            s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()
        ]
        if not sentences:
            sentences = [text.strip()]

        windows: list[tuple[str, int]] = []
        current_parts: list[str] = []
        current_tokens = 0

        for sentence in sentences:
            sent_tokens = self._count_tokens(sentence)
            if sent_tokens is None:
                return [(text, max_tokens)]

            if sent_tokens > max_tokens:
                if current_parts:
                    joined = " ".join(current_parts)
                    joined_toks = self._count_tokens(joined) or current_tokens
                    windows.append((joined, joined_toks))
                    current_parts = []
                    current_tokens = 0
                windows.extend(self._split_sentence_by_words(sentence, max_tokens))
                continue

            if not current_parts:
                current_parts = [sentence]
                current_tokens = sent_tokens
                continue

            candidate = f"{' '.join(current_parts)} {sentence}"
            cand_tokens = self._count_tokens(candidate)
            if cand_tokens is not None and cand_tokens <= max_tokens:
                current_parts.append(sentence)
                current_tokens = cand_tokens
            else:
                joined = " ".join(current_parts)
                joined_toks = self._count_tokens(joined) or current_tokens
                windows.append((joined, joined_toks))
                current_parts = [sentence]
                current_tokens = sent_tokens

        if current_parts:
            joined = " ".join(current_parts)
            joined_toks = self._count_tokens(joined) or current_tokens
            windows.append((joined, joined_toks))

        return windows

    def _split_sentence_by_words(
        self,
        sentence: str,
        max_tokens: int,
    ) -> list[tuple[str, int]]:
        """Word-boundary fallback when a single sentence exceeds ``max_tokens``."""
        words = sentence.split()
        if not words:
            return [(sentence, max_tokens)]

        windows: list[tuple[str, int]] = []
        current_words: list[str] = []
        current_tokens = 0

        for word in words:
            if not current_words:
                word_tokens = self._count_tokens(word) or 1
                current_words = [word]
                current_tokens = word_tokens
                continue

            candidate = f"{' '.join(current_words)} {word}"
            cand_tokens = self._count_tokens(candidate)
            if cand_tokens is not None and cand_tokens <= max_tokens:
                current_words.append(word)
                current_tokens = cand_tokens
            else:
                joined = " ".join(current_words)
                joined_toks = self._count_tokens(joined) or current_tokens
                windows.append((joined, joined_toks))
                current_words = [word]
                current_tokens = self._count_tokens(word) or 1

        if current_words:
            joined = " ".join(current_words)
            joined_toks = self._count_tokens(joined) or current_tokens
            windows.append((joined, joined_toks))

        return windows

    def _prepare_segments(
        self,
        text: str,
        *,
        input_index: int,
    ) -> tuple[list[tuple[str, int]], EmbeddingWindowEvent | None]:
        max_tokens = self.max_seq_length
        if max_tokens is None:
            return ([(text, 1)], None)

        token_count = self._count_tokens(text)
        if token_count is None or token_count <= max_tokens:
            return ([(text, token_count or 1)], None)

        if self._long_text_strategy == "raise":
            raise EmbeddingError(
                f"Input text at index {input_index} has {token_count} tokens, "
                f"exceeding model max_seq_length ({max_tokens})."
            )

        windows = self._split_oversized_text(text, max_tokens)
        event = EmbeddingWindowEvent(
            input_index=input_index,
            original_token_count=token_count,
            max_seq_length=max_tokens,
            window_count=len(windows),
            strategy=self._long_text_strategy,
        )
        logger.warning(
            "Input text (index=%d) has %d tokens (> max_seq_length=%d); "
            "applied %s across %d sentence-bounded windows to prevent silent truncation.",
            input_index,
            token_count,
            max_tokens,
            self._long_text_strategy,
            len(windows),
        )
        return (windows, event)

    def _finalize_vector(self, raw_vec: Any) -> list[float]:
        arr = np.asarray(raw_vec, dtype=np.float64)
        if arr.ndim != 1 or arr.shape[0] != self._dimension:
            raise EmbeddingError(
                f"Expected 1D embedding of dimension {self._dimension}, "
                f"received shape {arr.shape}."
            )
        if not np.all(np.isfinite(arr)):
            raise EmbeddingError("Embedding contains NaN or infinite values.")

        if self._normalize_embeddings:
            norm = float(np.linalg.norm(arr))
            if not math.isfinite(norm) or norm == 0.0:
                raise EmbeddingError("Embedding has zero or non-finite L2 norm.")
            if abs(norm - 1.0) > 1e-4:
                arr = arr / norm

        return [float(x) for x in arr.tolist()]

    def _pool_window_vectors(
        self,
        window_vectors: Sequence[Any],
        window_weights: Sequence[int],
    ) -> list[float]:
        stacked = np.asarray(window_vectors, dtype=np.float64)
        if stacked.ndim != 2 or stacked.shape[1] != self._dimension:
            raise EmbeddingError(
                f"Unexpected window embedding matrix shape {stacked.shape}."
            )
        if not np.all(np.isfinite(stacked)):
            raise EmbeddingError("Window embeddings contain NaN or infinite values.")

        weights = np.asarray(window_weights, dtype=np.float64)
        weight_sum = float(np.sum(weights))
        if weight_sum <= 0.0:
            weights = np.ones(len(window_vectors), dtype=np.float64)
            weight_sum = float(len(window_vectors))

        pooled = np.average(stacked, axis=0, weights=weights / weight_sum)
        return self._finalize_vector(pooled)

    def embed_text(self, text: str) -> list[float]:
        validated = self._validate_text(text)
        segments, event = self._prepare_segments(validated, input_index=0)
        self._last_windowing_events = (event,) if event is not None else ()

        try:
            if len(segments) == 1:
                embedding = _call_with_supported_kwargs(
                    self._model.encode,
                    segments[0][0],
                    convert_to_numpy=True,
                    normalize_embeddings=self._normalize_embeddings,
                    show_progress_bar=False,
                )
                return self._finalize_vector(embedding)

            window_texts = [seg_text for seg_text, _ in segments]
            window_weights = [seg_weight for _, seg_weight in segments]
            window_embeddings = _call_with_supported_kwargs(
                self._model.encode,
                window_texts,
                batch_size=self._batch_size,
                convert_to_numpy=True,
                normalize_embeddings=self._normalize_embeddings,
                show_progress_bar=False,
            )
            return self._pool_window_vectors(window_embeddings, window_weights)
        except EmbeddingError:
            raise
        except Exception as exc:
            logger.error("Failed to embed text: %s", exc)
            raise EmbeddingError("Embedding generation failed.") from exc

    def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            self._last_windowing_events = ()
            return []

        validated_texts = [
            self._validate_text(t, index=idx) for idx, t in enumerate(texts)
        ]

        flat_texts: list[str] = []
        spans: list[tuple[int, int, list[int]]] = []
        events: list[EmbeddingWindowEvent] = []

        for idx, text in enumerate(validated_texts):
            segments, event = self._prepare_segments(text, input_index=idx)
            if event is not None:
                events.append(event)
            start = len(flat_texts)
            for seg_text, _ in segments:
                flat_texts.append(seg_text)
            end = len(flat_texts)
            spans.append((start, end, [w for _, w in segments]))

        self._last_windowing_events = tuple(events)

        try:
            raw_embeddings = _call_with_supported_kwargs(
                self._model.encode,
                flat_texts,
                batch_size=self._batch_size,
                convert_to_numpy=True,
                normalize_embeddings=self._normalize_embeddings,
                show_progress_bar=False,
            )
            if len(raw_embeddings) != len(flat_texts):
                raise EmbeddingError(
                    f"Expected {len(flat_texts)} embeddings from backend, "
                    f"received {len(raw_embeddings)}."
                )

            results: list[list[float]] = []
            for start, end, weights in spans:
                if end - start == 1:
                    results.append(self._finalize_vector(raw_embeddings[start]))
                else:
                    results.append(
                        self._pool_window_vectors(raw_embeddings[start:end], weights)
                    )
            return results
        except EmbeddingError:
            raise
        except Exception as exc:
            logger.error("Failed to embed batch of %d texts: %s", len(texts), exc)
            raise EmbeddingError("Batch embedding generation failed.") from exc


def create_embedder(settings: Settings) -> EmbeddingModel:
    """Factory to create the configured CPU-capable embedding model."""
    return SentenceTransformerEmbedder(
        model_name=settings.embedding_model,
        expected_dimension=settings.embedding_dimension,
        device=settings.embedding_device,
        normalize_embeddings=settings.embedding_normalize,
    )
