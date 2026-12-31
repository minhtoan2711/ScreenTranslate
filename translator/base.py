"""Base translator interface with LRU caching and non-translatable text guards."""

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
    """Abstract offline translator with thread-safe LRU caching."""

    def __init__(self, cache_size: int = 512) -> None:
        self.cache_size = max(16, int(cache_size))
        self._cache: "OrderedDict[Tuple[str, str, str], str]" = OrderedDict()
        self._lock = threading.Lock()

    @abstractmethod
    def is_ready(self, source: str, target: str) -> bool:
        """Return True if the offline model for (source -> target) is available."""

    @abstractmethod
    def _translate_uncached(self, text: str, source: str, target: str) -> str:
        """Perform actual translation without checking the LRU cache."""

    def translate(self, text: str, source: str = "en", target: str = "vi") -> str:
        """Translate text using the LRU cache, skipping numbers/URLs."""
        if should_skip_translation(text):
            return text
        if source == target:
            return text

        key = (source, target, text.strip())
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached

        translated = self._translate_uncached(text.strip(), source, target)

        with self._lock:
            self._cache[key] = translated
            self._cache.move_to_end(key)
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
        return translated

    def translate_lines(
        self, lines: Sequence[str], source: str = "en", target: str = "vi"
    ) -> List[str]:
        """Translate a sequence of OCR lines while preserving line alignment."""
        return [self.translate(line, source=source, target=target) for line in lines]

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
