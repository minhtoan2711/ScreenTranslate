"""Native Windows 10/11 OCR adapter using `Windows.Media.Ocr` via `winocr`.

Runs in ~20-60 ms with zero extra model downloads when the English language
pack is installed on Windows. Safely reports unavailable elsewhere so the
engine automatically falls back to RapidOCR ONNX.
"""

from __future__ import annotations

import asyncio
import sys
import time
from typing import Any, List, Tuple

from PIL import Image

from ocr.geometry import OcrLine, group_boxes_into_lines_with_bbox


def is_windows_ocr_available() -> bool:
    """Return True if running on Windows and `winocr` is importable."""
    if sys.platform != "win32":
        return False
    try:
        import winocr  # noqa: F401

        return True
    except Exception:
        return False


def _extract_winocr_items(result: Any) -> List[Tuple[list, str, float]]:
    """Convert winocr result lines/words into polygon boxes for our line grouper."""
    items: List[Tuple[list, str, float]] = []
    lines = getattr(result, "lines", None) or []
    for line in lines:
        words = getattr(line, "words", None) or []
        text = getattr(line, "text", "") or ""
        if not text.strip():
            continue
        if words:
            xs = []
            ys = []
            for word in words:
                rect = getattr(word, "bounding_rect", None)
                if rect is None:
                    continue
                x = float(rect.x)
                y = float(rect.y)
                w = float(rect.width)
                h = float(rect.height)
                xs.extend([x, x + w])
                ys.extend([y, y + h])
            if xs and ys:
                x1, x2 = min(xs), max(xs)
                y1, y2 = min(ys), max(ys)
                box = [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
                items.append((box, text.strip(), 1.0))
                continue
        items.append(([[0, 0], [1, 0], [1, 1], [0, 1]], text.strip(), 1.0))
    return items


def run_windows_ocr(image: Image.Image, lang: str = "en") -> Tuple[List[OcrLine], str, float]:
    """Run Windows.Media.Ocr synchronously and return (lines, raw_text, elapsed_sec)."""
    import winocr

    t0 = time.time()
    rgb = image.convert("RGB")
    coro = winocr.recognize_pil(rgb, lang=lang)
    try:
        result = asyncio.run(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(coro)
        finally:
            loop.close()

    items = _extract_winocr_items(result)
    lines = group_boxes_into_lines_with_bbox(items, scale=1.0)
    raw_text = "\n".join(l.text for l in lines)
    return lines, raw_text, round(time.time() - t0, 3)
