"""Optional HTTP client for ReadInvoice-Offline's local OCR server (127.0.0.1:8765)."""

from __future__ import annotations

import io
import time
from typing import List

import requests
from PIL import Image

from ocr.engine import OcrResult
from ocr.geometry import OcrLine


class ReadInvoiceOcrClient:
    """Adapter that sends screenshots to ReadInvoice-Offline's FastAPI OCR server."""

    def __init__(self, base_url: str = "http://127.0.0.1:8765", timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def health_check(self) -> bool:
        """Return True if the local ReadInvoice-Offline server responds cleanly."""
        try:
            resp = requests.get(f"{self.base_url}/health", timeout=2.0)
            if resp.status_code != 200:
                return False
            data = resp.json()
            return bool(data.get("ok"))
        except Exception:
            return False

    def extract_lines(self, image: Image.Image, lang: str = "vi") -> OcrResult:
        """POST PNG bytes to `/ocr` on the running ReadInvoice-Offline server.

        Note: ReadInvoice-Offline's current `/ocr` endpoint returns `lines` without
        bounding boxes, so `has_bboxes` is set to False and the UI should fall back
        to Popup mode for displaying results.
        """
        t0 = time.time()
        buf = io.BytesIO()
        image.convert("RGB").save(buf, format="PNG")
        buf.seek(0)

        resp = requests.post(
            f"{self.base_url}/ocr",
            files={"file": ("screenshot.png", buf.getvalue(), "image/png")},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        if not payload.get("ok"):
            raise RuntimeError(payload.get("detail") or "ReadInvoice OCR server error")

        raw_lines: List[str] = payload.get("lines") or []
        lines = [
            OcrLine(text=line.strip(), bbox=(0, 0, 0, 0), confidence=1.0)
            for line in raw_lines
            if line and line.strip()
        ]
        raw_text = payload.get("rawText") or "\n".join(l.text for l in lines)
        elapsed = payload.get("elapsedSec")
        if elapsed is None:
            elapsed = round(time.time() - t0, 2)
        engine = payload.get("engine") or "ReadInvoice-Offline Server"

        return OcrResult(
            lines=lines,
            raw_text=raw_text,
            engine=engine,
            elapsed_sec=float(elapsed),
            has_bboxes=False,
        )
