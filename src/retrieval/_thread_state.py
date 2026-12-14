"""
Thread-local diagnostic state descriptors for shared Stage 8/8.1 retrievers.

Allows FastAPI worker threads to execute concurrent retrieval requests against a
single shared ``RetrievalPipeline`` without overwriting each other's per-request
``last_error`` or ``last_filtered_out_count`` diagnostics.
"""

from __future__ import annotations

import threading
from typing import Any


class ThreadLocalField:
    """Descriptor storing per-instance values isolated by OS worker thread."""

    def __init__(self, default: Any = None) -> None:
        self._default = default
        self._storage_attr = ""

    def __set_name__(self, owner: type[Any], name: str) -> None:
        self._storage_attr = f"__tl_{owner.__name__}_{name}"

    def _get_local(self, instance: Any) -> threading.local:
        local_obj = instance.__dict__.get(self._storage_attr)
        if local_obj is None:
            local_obj = threading.local()
            instance.__dict__[self._storage_attr] = local_obj
        return local_obj

    def __get__(self, instance: Any, owner: Any = None) -> Any:
        if instance is None:
            return self
        return getattr(self._get_local(instance), "value", self._default)

    def __set__(self, instance: Any, value: Any) -> None:
        self._get_local(instance).value = value
