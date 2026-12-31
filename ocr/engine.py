"""Ultra-lightweight ONNX OCR engine using `rapidocr_onnxruntime` (PP-OCR ONNX).

No PyTorch, no PaddlePaddle, no GPU required:
- Bundled PP-OCR ONNX models (~20 MB) run directly on ONNX Runtime.
- Preserves exact bounding boxes (x1, y1, x2, y2) for game/screen overlays.
- Fast CPU inference suitable for subtitles and styled game fonts.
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
    """Lazy-loaded RapidOCR (PP-OCR ONNX Runtime) engine."""

    def __init__(
        self,
        upscale_min_width: int = 1200,
        rapidocr_loader: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.upscale_min_width = upscale_min_width
        self._loader = rapidocr_loader or _default_load_rapidocr
        self._lock = threading.Lock()
        self._engine: Any = None

    def get_engine(self) -> Any:
        with self._lock:
            if self._engine is None:
                self._engine = self._loader()
            return self._engine

    def extract_lines(self, image: Image.Image, lang: str = "en") -> OcrResult:
        """Detect and recognize text lines in `image` via RapidOCR ONNX."""
        t0 = time.time()
        rgb_img = image.convert("RGB")
        work_img, scale = upscale_if_small(
            rgb_img, min_width=self.upscale_min_width
        )

        engine = self.get_engine()
        np_img = np.array(work_img)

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
