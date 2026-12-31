"""Native Windows 10/11 OCR adapter using `Windows.Media.Ocr` via `winocr`.

Runs in ~20-60 ms with zero extra model downloads when an English language
pack (e.g. `en-US`, `en-GB`, or `en`) is installed on Windows.

Note: `winocr.recognize_pil_sync()` returns a plain Python `dict` via
`picklify()`, whereas `winocr.recognize_pil()` returns a WinRT object.
`_extract_winocr_items()` handles both formats safely.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from pathlib import Path
from typing import Any, List, Tuple

from PIL import Image

from ocr.geometry import OcrLine, group_boxes_into_lines_with_bbox

_LOG_PATH = Path.home() / ".screentranslate" / "debug.log"


def _log_debug(message: str) -> None:
    try:
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
    except Exception:
        pass
    logging.getLogger(__name__).debug(message)


def _field(obj: Any, name: str, default: Any = None) -> Any:
    """Read a field from either a dict (recognize_pil_sync) or a WinRT object."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def is_windows_ocr_available() -> bool:
    """Return True if running on Windows and `winocr` is importable."""
    if sys.platform != "win32":
        return False
    try:
        import winocr  # noqa: F401

        return True
    except Exception as exc:
        _log_debug(f"winocr import failed: {exc}")
        return False


def _extract_winocr_items(result: Any) -> List[Tuple[list, str, float]]:
    """Convert winocr dict or WinRT result into polygon boxes for line grouping."""
    items: List[Tuple[list, str, float]] = []
    lines = _field(result, "lines") or []
    for line in lines:
        words = _field(line, "words") or []
        text = _field(line, "text", "") or ""
        if not text.strip():
            continue
        if words:
            xs: List[float] = []
            ys: List[float] = []
            for word in words:
                rect = _field(word, "bounding_rect")
                if rect is None:
                    continue
                x = _field(rect, "x")
                y = _field(rect, "y")
                w = _field(rect, "width")
                h = _field(rect, "height")
                if None in (x, y, w, h):
                    continue
                xf, yf, wf, hf = float(x), float(y), float(w), float(h)
                xs.extend([xf, xf + wf])
                ys.extend([yf, yf + hf])
            if xs and ys:
                x1, x2 = min(xs), max(xs)
                y1, y2 = min(ys), max(ys)
                box = [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
                items.append((box, text.strip(), 1.0))
                continue
        items.append(([[0, 0], [1, 0], [1, 1], [0, 1]], text.strip(), 1.0))

    if not items:
        fallback_text = _field(result, "text", "") or ""
        for idx, raw_line in enumerate(fallback_text.splitlines()):
            clean = raw_line.strip()
            if clean:
                y = float(idx * 24)
                items.append(([[0, y], [100, y], [100, y + 18], [0, y + 18]], clean, 1.0))
    return items


def _run_coro(coro: Any) -> Any:
    try:
        return asyncio.run(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


def _lang_candidates(lang: str) -> List[str]:
    norm = (lang or "en").lower()
    if norm == "en":
        return ["en-US", "en-GB", "en"]
    if norm == "vi":
        return ["vi-VN", "vi"]
    return [lang]


def run_windows_ocr(
    image: Image.Image, lang: str = "en"
) -> Tuple[List[OcrLine], str, float]:
    """Run Windows.Media.Ocr synchronously, trying BCP-47 language candidates."""
    import winocr

    t0 = time.time()
    rgb = image.convert("RGB")
    last_exc: Exception | None = None
    result = None

    for candidate in _lang_candidates(lang):
        try:
            if hasattr(winocr, "recognize_pil_sync"):
                result = winocr.recognize_pil_sync(rgb, lang=candidate)
            else:
                result = _run_coro(winocr.recognize_pil(rgb, lang=candidate))
            break
        except Exception as exc:
            last_exc = exc
            _log_debug(f"winocr failed for lang='{candidate}': {exc}")

    if result is None:
        raise RuntimeError(f"Windows OCR failed for {lang}: {last_exc}")

    items = _extract_winocr_items(result)
    lines = group_boxes_into_lines_with_bbox(items, scale=1.0)
    raw_text = "\n".join(l.text for l in lines)
    return lines, raw_text, round(time.time() - t0, 3)
