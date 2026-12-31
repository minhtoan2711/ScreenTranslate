"""Lightweight PaddleOCR-only engine (no VietOCR / PyTorch dependency).

Supports both English ('en') and Vietnamese ('vi') using PaddleOCR's compact
built-in models while preserving merged line bounding boxes for overlays.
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


def _default_load_paddle(lang: str) -> Any:
    from paddleocr import PaddleOCR

    return PaddleOCR(
        use_angle_cls=False,
        lang=lang,
        det=True,
        rec=True,
        show_log=False,
    )


def _parse_paddle_det_rec_output(result: Any) -> List[Tuple[Any, str, float]]:
    """Normalize PaddleOCR det+rec output across 2.7-2.9 formats."""
    parsed: List[Tuple[Any, str, float]] = []
    if not result:
        return parsed
    page = result[0] if isinstance(result, list) and result else result
    if not isinstance(page, list):
        return parsed

    for entry in page:
        if not isinstance(entry, (list, tuple)) or len(entry) < 2:
            continue
        box, rec = entry[0], entry[1]
        if isinstance(rec, (list, tuple)) and len(rec) >= 2:
            text, conf = rec[0], rec[1]
            if isinstance(text, str) and text.strip():
                try:
                    conf_val = float(conf)
                except (TypeError, ValueError):
                    conf_val = 1.0
                parsed.append((box, text.strip(), conf_val))
    return parsed


class EmbeddedOcrEngine:
    """Lazy-loaded PaddleOCR-only engine for English and Vietnamese."""

    def __init__(
        self,
        upscale_min_width: int = 1400,
        paddle_loader: Optional[Callable[[str], Any]] = None,
    ) -> None:
        self.upscale_min_width = upscale_min_width
        self._paddle_loader = paddle_loader or _default_load_paddle
        self._lock = threading.Lock()
        self._models: dict[str, Any] = {}

    def get_model(self, lang: str) -> Any:
        normalized = "vi" if (lang or "en").lower() == "vi" else "en"
        with self._lock:
            if normalized not in self._models:
                self._models[normalized] = self._paddle_loader(normalized)
            return self._models[normalized]

    def extract_lines(self, image: Image.Image, lang: str = "en") -> OcrResult:
        """Detect and recognize text lines in `image` for `'en'` or `'vi'`."""
        t0 = time.time()
        normalized_lang = "vi" if (lang or "en").lower() == "vi" else "en"
        rgb_img = image.convert("RGB")
        work_img, scale = upscale_if_small(
            rgb_img, min_width=self.upscale_min_width
        )

        model = self.get_model(normalized_lang)
        np_img = np.array(work_img)

        raw_out = model.ocr(np_img, det=True, rec=True, cls=False)
        items = _parse_paddle_det_rec_output(raw_out)

        lines = group_boxes_into_lines_with_bbox(items, scale=scale)
        raw_text = "\n".join(line.text for line in lines)
        engine_name = f"PaddleOCR ({normalized_lang.upper()})"
        return OcrResult(
            lines=lines,
            raw_text=raw_text,
            engine=engine_name,
            elapsed_sec=round(time.time() - t0, 2),
            has_bboxes=True,
        )
