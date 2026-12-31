"""Base translator interface with LRU caching, batching, and non-translatable guards."""

from __future__ import annotations

import re
import threading
from abc import ABC, abstractmethod
from collections import OrderedDict
from typing import List, Sequence, Tuple

_HAS_LETTERS_RE = re.compile(r"[^\W\d_]", re.UNICODE)
_URL_ONLY_RE = re.compile(r"^\s*https?://\S+\s*$", re.IGNORECASE)


def should_skip_translation(text: str) -> bool:
    """Skip empty strings, pure numbers/punctuation, or standalone URLs."""
    stripped = (text or "").strip()
    if not stripped:
        return True
    if _URL_ONLY_RE.match(stripped):
        return True
    return _HAS_LETTERS_RE.search(stripped) is None


class TranslatorBase(ABC):
    """Abstract translator with thread-safe LRU caching and optional batch support."""

    def __init__(self, cache_size: int = 512) -> None:
        self.cache_size = max(16, int(cache_size))
        self._cache: "OrderedDict[Tuple[str, str, str], str]" = OrderedDict()
        self._lock = threading.Lock()

    @abstractmethod
    def is_ready(self, source: str, target: str) -> bool:
        """Return True if the model/backend for (source -> target) is available."""

    @abstractmethod
    def _translate_uncached(self, text: str, source: str, target: str) -> str:
        """Perform actual translation without checking the LRU cache."""

    def _translate_batch_uncached(
        self, texts: Sequence[str], source: str, target: str
    ) -> List[str]:
        """Translate multiple strings; subclasses can override to send 1 request."""
        return [self._translate_uncached(t, source, target) for t in texts]

    def _get_cached(self, key: Tuple[str, str, str]) -> str | None:
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
            return cached

    def _put_cached(self, key: Tuple[str, str, str], value: str) -> None:
        with self._lock:
            self._cache[key] = value
            self._cache.move_to_end(key)
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)

    def translate(self, text: str, source: str = "en", target: str = "vi") -> str:
        """Translate text using the LRU cache, skipping numbers/URLs."""
        if should_skip_translation(text):
            return text
        if source == target:
            return text

        key = (source, target, text.strip())
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        translated = self._translate_uncached(text.strip(), source, target)
        self._put_cached(key, translated)
        return translated

    def translate_lines(
        self, lines: Sequence[str], source: str = "en", target: str = "vi"
    ) -> List[str]:
        """Translate lines in a single batched backend call for uncached entries."""
        if source == target:
            return list(lines)

        results: List[str] = list(lines)
        pending_indices: List[int] = []
        pending_texts: List[str] = []

        for idx, line in enumerate(lines):
            if should_skip_translation(line):
                results[idx] = line
                continue
            key = (source, target, line.strip())
            cached = self._get_cached(key)
            if cached is not None:
                results[idx] = cached
            else:
                pending_indices.append(idx)
                pending_texts.append(line.strip())

        if pending_texts:
            translated_batch = self._translate_batch_uncached(
                pending_texts, source, target
            )
            for idx, orig, tr_text in zip(
                pending_indices, pending_texts, translated_batch
            ):
                results[idx] = tr_text
                self._put_cached((source, target, orig), tr_text)

        return results

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
