"""Fast Microsoft Edge Translator with automatic Google Translate fallback.

Optimizations:
- Reusable `requests.Session()` for HTTP keep-alive.
- Cached Edge auth token (refreshed proactively after 8 minutes).
- Tight 2.5s timeout so a broken/slow Edge endpoint never stalls the UI.
- 60s circuit-breaker cooldown: if Edge fails, go straight to Google Translate
  for the next 60s instead of repeatedly paying the timeout penalty.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, List, Optional, Sequence

import requests

from ocr.win_ocr import _log_debug
from translator.base import TranslatorBase
from translator.online_engine import OnlineTranslator

EDGE_AUTH_URL = "https://edge.microsoft.com/translate/auth"
EDGE_TRANSLATE_URL = (
    "https://api-edge.cognitive.microsofttranslator.com/translate"
)
_BATCH_SEP = "\n<<<STSEP>>>\n"
_TOKEN_TTL_SEC = 480.0
_CIRCUIT_COOLDOWN_SEC = 60.0
_EDGE_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)


class EdgeTranslator(TranslatorBase):
    """Primary Edge translator backed by fast circuit-broken Google fallback."""

    def __init__(
        self,
        cache_size: int = 512,
        timeout: float = 2.5,
        fallback: Optional[TranslatorBase] = None,
        session: Optional[requests.Session] = None,
        http_get: Optional[Callable[..., Any]] = None,
        http_post: Optional[Callable[..., Any]] = None,
    ) -> None:
        super().__init__(cache_size=cache_size)
        self.timeout = timeout
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": _EDGE_UA})
        self._http_get = http_get or self._session.get
        self._http_post = http_post or self._session.post
        self._fallback = fallback or OnlineTranslator(cache_size=cache_size)
        self._token_lock = threading.Lock()
        self._token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._edge_disabled_until: float = 0.0
        self.last_engine_name: str = "Edge"

    def is_ready(self, source: str, target: str) -> bool:
        return True

    def _is_edge_cooling_down(self) -> bool:
        return time.time() < self._edge_disabled_until

    def _trip_circuit(self, reason: Exception) -> None:
        _log_debug(f"EdgeTranslator fallback to Google (cooldown 60s): {reason}")
        self._edge_disabled_until = time.time() + _CIRCUIT_COOLDOWN_SEC

    def _get_token(self, force_refresh: bool = False) -> str:
        with self._token_lock:
            now = time.time()
            if not force_refresh and self._token and now < self._token_expires_at:
                return self._token
            resp = self._http_get(
                EDGE_AUTH_URL,
                headers={"User-Agent": _EDGE_UA},
                timeout=self.timeout,
            )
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
            "User-Agent": _EDGE_UA,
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
        if not self._is_edge_cooling_down():
            try:
                out = self._call_edge(text, source, target)
                self.last_engine_name = "Edge"
                return out
            except Exception as exc:
                self._trip_circuit(exc)

        out = self._fallback.translate(text, source=source, target=target)
        self.last_engine_name = "Google"
        return out

    def _translate_batch_uncached(
        self, texts: Sequence[str], source: str, target: str
    ) -> List[str]:
        if len(texts) == 1:
            return [self._translate_uncached(texts[0], source, target)]

        if not self._is_edge_cooling_down():
            joined = _BATCH_SEP.join(texts)
            try:
                translated = self._call_edge(joined, source, target)
                parts = [p.strip() for p in translated.split("<<<STSEP>>>")]
                if len(parts) == len(texts):
                    self.last_engine_name = "Edge"
                    return parts
            except Exception as exc:
                self._trip_circuit(exc)

        out = self._fallback.translate_lines(texts, source=source, target=target)
        self.last_engine_name = "Google"
        return out
