"""Native Windows 10/11 OCR adapter using `Windows.Media.Ocr` via `winocr`.

Preserves Windows OCR's native line/column segmentation (never merges across
separate columns!) and gently upscales small captures 1.5x (LANCZOS, color)
because Windows.Media.Ocr accuracy drops on very small UI/web fonts.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from pathlib import Path
from typing import Any, List, Tuple

from PIL import Image

from ocr.geometry import OcrLine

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


def _prepare_winocr_image(image: Image.Image) -> Tuple[Image.Image, float]:
    """Upscale small screenshots 1.5x to sharpen tiny characters for Windows OCR."""
    rgb = image.convert("RGB")
    if rgb.width < 900 or rgb.height < 260:
        scale = 1.5
        resized = rgb.resize(
            (int(round(rgb.width * scale)), int(round(rgb.height * scale))),
            Image.Resampling.LANCZOS,
        )
        return resized, scale
    return rgb, 1.0


def _extract_winocr_lines(result: Any, scale: float = 1.0) -> List[OcrLine]:
    """Convert winocr dict or WinRT result directly into OcrLines preserving columns."""
    inv = 1.0 / scale if scale and scale > 0 else 1.0
    out: List[OcrLine] = []
    lines = _field(result, "lines") or []
    for line in lines:
        words = _field(line, "words") or []
        text = (_field(line, "text", "") or "").strip()
        if not text:
            continue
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
            bbox = (
                max(0, int(round(min(xs) * inv))),
                max(0, int(round(min(ys) * inv))),
                max(0, int(round(max(xs) * inv))),
                max(0, int(round(max(ys) * inv))),
            )
        else:
            bbox = (0, len(out) * 20, 100, len(out) * 20 + 18)
        out.append(OcrLine(text=text, bbox=bbox, confidence=1.0))

    if not out:
        fallback_text = _field(result, "text", "") or ""
        for idx, raw_line in enumerate(fallback_text.splitlines()):
            clean = raw_line.strip()
            if clean:
                y = idx * 24
                out.append(OcrLine(text=clean, bbox=(0, y, 100, y + 18), confidence=1.0))
    return out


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
    """Run Windows.Media.Ocr synchronously, preserving native column lines."""
    import winocr

    t0 = time.time()
    work_img, scale = _prepare_winocr_image(image)
    last_exc: Exception | None = None
    result = None

    for candidate in _lang_candidates(lang):
        try:
            if hasattr(winocr, "recognize_pil_sync"):
                result = winocr.recognize_pil_sync(work_img, lang=candidate)
            else:
                result = _run_coro(winocr.recognize_pil(work_img, lang=candidate))
            break
        except Exception as exc:
            last_exc = exc
            _log_debug(f"winocr failed for lang='{candidate}': {exc}")

    if result is None:
        raise RuntimeError(f"Windows OCR failed for {lang}: {last_exc}")

    lines = _extract_winocr_lines(result, scale=scale)
    raw_text = "\n".join(l.text for l in lines)
    return lines, raw_text, round(time.time() - t0, 3)
