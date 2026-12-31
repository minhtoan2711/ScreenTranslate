"""Fast tiered OCR engine: Windows.Media.Ocr (default on Win) -> RapidOCR ONNX fallback.

Optimizations:
- Prefers native Windows.Media.Ocr (~20-60 ms, 0 MB model download).
- Falls back cleanly to RapidOCR ONNX with `use_cls=False` (horizontal screen text
  doesn't need 180-degree rotation detection, saving ~20% CPU time).
- Supports background `warmup()` to avoid first-capture lag.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Tuple

import numpy as np
from PIL import Image

from ocr.geometry import (
    OcrLine,
    group_boxes_into_lines_with_bbox,
    upscale_if_small,
)
from ocr.win_ocr import _log_debug, is_windows_ocr_available, run_windows_ocr


@dataclass
class OcrResult:
    """Structured OCR output returned to the worker/UI."""

    lines: List[OcrLine]
    raw_text: str
    engine: str
    elapsed_sec: float
    has_bboxes: bool = True


def _default_load_rapidocr() -> Any:
    from rapidocr_onnxruntime import RapidOCR

    try:
        return RapidOCR(use_cls=False)
    except TypeError:
        return RapidOCR()


def _parse_rapidocr_output(result: Any) -> List[Tuple[Any, str, float]]:
    """Normalize RapidOCR output: list of [box, text, score]."""
    parsed: List[Tuple[Any, str, float]] = []
    if not result:
        return parsed

    for entry in result:
        if not isinstance(entry, (list, tuple)) or len(entry) < 3:
            continue
        box, text, score = entry[0], entry[1], entry[2]
        if isinstance(text, str) and text.strip():
            try:
                conf = float(score)
            except (TypeError, ValueError):
                conf = 1.0
            parsed.append((box, text.strip(), conf))
    return parsed


class EmbeddedOcrEngine:
    """Tiered OCR engine preferring Windows OCR with RapidOCR ONNX fallback."""

    def __init__(
        self,
        upscale_min_width: int = 0,
        backend: str = "auto",
        rapidocr_loader: Optional[Callable[[], Any]] = None,
        win_ocr_runner: Optional[Callable[[Image.Image, str], Tuple[List[OcrLine], str, float]]] = None,
        win_ocr_checker: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.upscale_min_width = upscale_min_width
        self.backend = backend
        self._loader = rapidocr_loader or _default_load_rapidocr
        self._win_ocr_runner = win_ocr_runner or run_windows_ocr
        self._win_ocr_checker = win_ocr_checker or is_windows_ocr_available
        self._lock = threading.Lock()
        self._engine: Any = None
        self._win_ocr_failed = False

    def get_engine(self) -> Any:
        with self._lock:
            if self._engine is None:
                self._engine = self._loader()
            return self._engine

    def warmup(self) -> None:
        """Optionally preload RapidOCR in a daemon thread when not using Windows OCR."""
        if self.backend == "rapidocr" or not self._win_ocr_checker():
            threading.Thread(target=self.get_engine, daemon=True).start()

    def _run_rapidocr(self, image: Image.Image) -> OcrResult:
        t0 = time.time()
        rgb_img = image.convert("RGB")
        work_img, scale = upscale_if_small(
            rgb_img, min_width=self.upscale_min_width
        )
        engine = self.get_engine()
        np_img = np.array(work_img)
        try:
            raw_out, _elapse = engine(np_img, use_cls=False)
        except TypeError:
            raw_out, _elapse = engine(np_img)
        items = _parse_rapidocr_output(raw_out)
        lines = group_boxes_into_lines_with_bbox(items, scale=scale)
        raw_text = "\n".join(line.text for line in lines)
        return OcrResult(
            lines=lines,
            raw_text=raw_text,
            engine="PP-OCR ONNX",
            elapsed_sec=round(time.time() - t0, 2),
            has_bboxes=True,
        )

    def extract_lines(self, image: Image.Image, lang: str = "en") -> OcrResult:
        """Extract text lines using Windows OCR first (auto) or RapidOCR ONNX."""
        if (
            self.backend == "auto"
            and not self._win_ocr_failed
            and self._win_ocr_checker()
        ):
            try:
                lines, raw_text, elapsed = self._win_ocr_runner(image, lang)
                return OcrResult(
                    lines=lines,
                    raw_text=raw_text,
                    engine="Windows OCR",
                    elapsed_sec=round(elapsed, 2),
                    has_bboxes=True,
                )
            except Exception as exc:
                _log_debug(f"EmbeddedOcrEngine falling back to RapidOCR: {exc}")
                self._win_ocr_failed = True

        return self._run_rapidocr(image)
