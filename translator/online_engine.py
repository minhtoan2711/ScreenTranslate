"""Fast online EN <-> VI translator using a reusable requests.Session and batching.

Zero local model weight (0 MB) and no PyTorch dependency.
"""

from __future__ import annotations

from typing import Any, Callable, List, Optional, Sequence

import requests

from translator.base import TranslatorBase

GOOGLE_TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"
_BATCH_SEP = "\n<<<STSEP>>>\n"


class OnlineTranslator(TranslatorBase):
    """Fast online translator backed by Google Translate with TCP keep-alive."""

    def __init__(
        self,
        cache_size: int = 512,
        timeout: float = 10.0,
        http_get: Optional[Callable[..., Any]] = None,
    ) -> None:
        super().__init__(cache_size=cache_size)
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "Mozilla/5.0"})
        self._http_get = http_get or self._session.get

    def is_ready(self, source: str, target: str) -> bool:
        return True

    def _call_api(self, text: str, source: str, target: str) -> str:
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

    def _translate_uncached(self, text: str, source: str, target: str) -> str:
        return self._call_api(text, source, target)

    def _translate_batch_uncached(
        self, texts: Sequence[str], source: str, target: str
    ) -> List[str]:
        if len(texts) == 1:
            return [self._call_api(texts[0], source, target)]

        joined = _BATCH_SEP.join(texts)
        translated = self._call_api(joined, source, target)
        parts = [p.strip() for p in translated.split("<<<STSEP>>>")]
        if len(parts) == len(texts):
            return parts
        # Safe fallback if separator was altered by translator
        return [self._call_api(t, source, target) for t in texts]
