"""Screen capture helpers backed by `mss` (multi-monitor aware)."""

from __future__ import annotations

from typing import Tuple

import mss
from PIL import Image


def capture_region(left: int, top: int, width: int, height: int) -> Image.Image:
    """Capture a screen rectangle in physical/virtual coordinates as RGB PIL Image."""
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid capture size: {width}x{height}")
    monitor = {
        "left": int(left),
        "top": int(top),
        "width": int(width),
        "height": int(height),
    }
    with mss.mss() as sct:
        shot = sct.grab(monitor)
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


def virtual_screen_geometry() -> Tuple[int, int, int, int]:
    """Return (left, top, width, height) covering all connected monitors."""
    with mss.mss() as sct:
        mon = sct.monitors[0]
        return (
            int(mon["left"]),
            int(mon["top"]),
            int(mon["width"]),
            int(mon["height"]),
        )
