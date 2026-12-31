"""Fast Microsoft Edge Translator with automatic Google Translate fallback.

Uses:
- A reusable `requests.Session()` for HTTP keep-alive.
- Cached Edge auth token (refreshed automatically before expiry).
- Single-request batching via `TranslatorBase.translate_lines()`.
- Automatic transparent fallback to `OnlineTranslator` (Google Translate) if
  Edge returns 401/403/429, times out, or changes format.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, List, Optional, Sequence

import requests

from translator.base import TranslatorBase
from translator.online_engine import OnlineTranslator

EDGE_AUTH_URL = "https://edge.microsoft.com/translate/auth"
EDGE_TRANSLATE_URL = (
    "https://api-edge.cognitive.microsofttranslator.com/translate"
)
_BATCH_SEP = "\n<<<STSEP>>>\n"
_TOKEN_TTL_SEC = 480.0  # Refresh proactively after 8 minutes


class EdgeTranslator(TranslatorBase):
    """Primary Edge translator backed by automatic Google Translate fallback."""

    def __init__(
        self,
        cache_size: int = 512,
        timeout: float = 6.0,
        fallback: Optional[TranslatorBase] = None,
        session: Optional[requests.Session] = None,
        http_get: Optional[Callable[..., Any]] = None,
        http_post: Optional[Callable[..., Any]] = None,
    ) -> None:
        super().__init__(cache_size=cache_size)
        self.timeout = timeout
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": "Mozilla/5.0"})
        self._http_get = http_get or self._session.get
        self._http_post = http_post or self._session.post
        self._fallback = fallback or OnlineTranslator(cache_size=cache_size)
        self._token_lock = threading.Lock()
        self._token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self.last_engine_name: str = "Edge"

    def is_ready(self, source: str, target: str) -> bool:
        return True

    def _get_token(self, force_refresh: bool = False) -> str:
        with self._token_lock:
            now = time.time()
            if not force_refresh and self._token and now < self._token_expires_at:
                return self._token
            resp = self._http_get(EDGE_AUTH_URL, timeout=self.timeout)
            resp.raise_for_status()
            token = (resp.text or "").strip()
            if not token:
                raise RuntimeError("Edge auth returned empty token.")
            self._token = token
            self._token_expires_at = now + _TOKEN_TTL_SEC
            return token

    def _call_edge(self, text: str, source: str, target: str) -> str:
        token = self._get_token()
        params = {"api-version": "3.0", "from": source, "to": target}
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        resp = self._http_post(
            EDGE_TRANSLATE_URL,
            params=params,
            headers=headers,
            json=[{"Text": text}],
            timeout=self.timeout,
        )
        if resp.status_code in (401, 403):
            token = self._get_token(force_refresh=True)
            headers["Authorization"] = f"Bearer {token}"
            resp = self._http_post(
                EDGE_TRANSLATE_URL,
                params=params,
                headers=headers,
                json=[{"Text": text}],
                timeout=self.timeout,
            )
        resp.raise_for_status()
        payload = resp.json()
        return str(payload[0]["translations"][0]["text"]).strip()

    def _translate_uncached(self, text: str, source: str, target: str) -> str:
        try:
            out = self._call_edge(text, source, target)
            self.last_engine_name = "Edge"
            return out
        except Exception:
            out = self._fallback.translate(text, source=source, target=target)
            self.last_engine_name = "Google"
            return out

    def _translate_batch_uncached(
        self, texts: Sequence[str], source: str, target: str
    ) -> List[str]:
        if len(texts) == 1:
            return [self._translate_uncached(texts[0], source, target)]

        joined = _BATCH_SEP.join(texts)
        try:
            translated = self._call_edge(joined, source, target)
            parts = [p.strip() for p in translated.split("<<<STSEP>>>")]
            if len(parts) == len(texts):
                self.last_engine_name = "Edge"
                return parts
        except Exception:
            pass

        out = self._fallback.translate_lines(texts, source=source, target=target)
        self.last_engine_name = "Google"
        return out
