"""Lightweight online EN <-> VI translator (0 MB local model, no PyTorch)."""

from __future__ import annotations

from typing import Any, Callable, Optional

import requests

from translator.base import TranslatorBase

GOOGLE_TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"


class OnlineTranslator(TranslatorBase):
    """Fast online translator backed by Google Translate's public endpoint."""

    def __init__(
        self,
        cache_size: int = 512,
        timeout: float = 10.0,
        http_get: Optional[Callable[..., Any]] = None,
    ) -> None:
        super().__init__(cache_size=cache_size)
        self.timeout = timeout
        self._http_get = http_get or requests.get

    def is_ready(self, source: str, target: str) -> bool:
        return True

    def _translate_uncached(self, text: str, source: str, target: str) -> str:
        params = {
            "client": "gtx",
            "sl": source,
            "tl": target,
            "dt": "t",
            "q": text,
        }
        resp = self._http_get(
            GOOGLE_TRANSLATE_URL,
            params=params,
            timeout=self.timeout,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
            raise RuntimeError("Phản hồi dịch online không hợp lệ.")
        chunks = [
            seg[0]
            for seg in payload[0]
            if isinstance(seg, list) and seg and isinstance(seg[0], str)
        ]
        if not chunks:
            return text
        return "".join(chunks).strip()
