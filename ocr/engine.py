"""Embedded OCR engine reusing ReadInvoice-Offline's PaddleOCR + VietOCR architecture.

Design:
- Detection: PaddleOCR(det=True, rec=False) for strong text-line localization on UI/docs.
- Recognition:
    * lang='vi': VietOCR (vgg_transformer) — identical to ReadInvoice-Offline.
    * lang='en': PaddleOCR(lang='en', det=False, rec=True) — faster and avoids
      Vietnamese diacritic hallucinations on pure English text.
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
    crop_box_to_pil,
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


def _default_load_detector() -> Any:
    from paddleocr import PaddleOCR

    return PaddleOCR(
        use_angle_cls=False,
        lang="en",
        det=True,
        rec=False,
        show_log=False,
    )


def _default_load_en_recognizer() -> Any:
    from paddleocr import PaddleOCR

    return PaddleOCR(
        use_angle_cls=False,
        lang="en",
        det=False,
        rec=True,
        show_log=False,
    )


def _default_load_vi_recognizer() -> Any:
    from vietocr.tool.config import Cfg
    from vietocr.tool.predictor import Predictor

    cfg = Cfg.load_config_from_name("vgg_transformer")
    cfg["cnn"]["pretrained"] = False
    cfg["device"] = "cpu"
    return Predictor(cfg)


def _parse_paddle_rec_output(result: Any) -> Tuple[str, float]:
    """Normalize PaddleOCR rec-only output across 2.7-2.9 formats."""
    if not result:
        return "", 0.0
    first = result[0]
    if not first:
        return "", 0.0
    # Typical format: [[('Hello world', 0.99)]] or [('Hello world', 0.99)]
    candidate = first[0] if isinstance(first, list) else first
    if isinstance(candidate, (list, tuple)) and len(candidate) >= 2:
        text, conf = candidate[0], candidate[1]
        if isinstance(text, str):
            try:
                return text, float(conf)
            except (TypeError, ValueError):
                return text, 1.0
    return "", 0.0


class EmbeddedOcrEngine:
    """Lazy-loaded dual-recognizer OCR engine (PaddleOCR EN / VietOCR VI)."""

    def __init__(
        self,
        upscale_min_width: int = 1400,
        detector_loader: Optional[Callable[[], Any]] = None,
        en_recognizer_loader: Optional[Callable[[], Any]] = None,
        vi_recognizer_loader: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.upscale_min_width = upscale_min_width
        self._detector_loader = detector_loader or _default_load_detector
        self._en_recognizer_loader = (
            en_recognizer_loader or _default_load_en_recognizer
        )
        self._vi_recognizer_loader = (
            vi_recognizer_loader or _default_load_vi_recognizer
        )

        self._lock = threading.Lock()
        self._detector: Any = None
        self._en_recognizer: Any = None
        self._vi_recognizer: Any = None

    def get_detector(self) -> Any:
        with self._lock:
            if self._detector is None:
                self._detector = self._detector_loader()
            return self._detector

    def get_recognizer(self, lang: str) -> Any:
        normalized = (lang or "en").lower()
        with self._lock:
            if normalized == "vi":
                if self._vi_recognizer is None:
                    self._vi_recognizer = self._vi_recognizer_loader()
                return self._vi_recognizer
            if self._en_recognizer is None:
                self._en_recognizer = self._en_recognizer_loader()
            return self._en_recognizer

    def extract_lines(self, image: Image.Image, lang: str = "en") -> OcrResult:
        """Detect and recognize text lines in `image` for language `'en'` or `'vi'`."""
        t0 = time.time()
        normalized_lang = (lang or "en").lower()
        rgb_img = image.convert("RGB")
        work_img, scale = upscale_if_small(
            rgb_img, min_width=self.upscale_min_width
        )

        detector = self.get_detector()
        recognizer = self.get_recognizer(normalized_lang)
        np_img = np.array(work_img)

        det_result = detector.ocr(np_img, det=True, rec=False, cls=False)
        boxes = det_result[0] if det_result and det_result[0] else []

        items: List[Tuple[Any, str, float]] = []
        for box in boxes:
            try:
                crop = crop_box_to_pil(work_img, box, pad=3)
                if normalized_lang == "vi":
                    text = recognizer.predict(crop)
                    conf = 1.0
                else:
                    rec_out = recognizer.ocr(
                        np.array(crop), det=False, rec=True, cls=False
                    )
                    text, conf = _parse_paddle_rec_output(rec_out)
                if text and text.strip():
                    items.append((box, text, conf))
            except Exception:
                continue

        lines = group_boxes_into_lines_with_bbox(items, scale=scale)
        raw_text = "\n".join(line.text for line in lines)
        engine_name = (
            "PaddleOCR + VietOCR (VI)"
            if normalized_lang == "vi"
            else "PaddleOCR (EN)"
        )
        return OcrResult(
            lines=lines,
            raw_text=raw_text,
            engine=engine_name,
            elapsed_sec=round(time.time() - t0, 2),
            has_bboxes=True,
        )
