"""Translucent dashed border preview marking the pinned fixed translation region.

On Windows 10 (2004+) / Windows 11, applies `SetWindowDisplayAffinity` with
`WDA_EXCLUDEFROMCAPTURE` (0x11) so the dashed frame is completely invisible to
screen-capture APIs like `mss` and never pollutes OCR results.
"""

from __future__ import annotations

import ctypes
import sys

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

_WDA_EXCLUDEFROMCAPTURE = 0x00000011


def _exclude_from_capture(widget: QWidget) -> bool:
    """Ask Windows DWM to exclude this overlay window from screenshots."""
    if sys.platform != "win32":
        return False
    try:
        hwnd = int(widget.winId())
        user32 = ctypes.windll.user32
        return bool(user32.SetWindowDisplayAffinity(hwnd, _WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


class RegionFrameOverlay(QWidget):
    """Non-interactive visual frame showing where `saved_region` sits on screen."""

    def __init__(self) -> None:
        super().__init__()
        self._label = ""
        self._excluded_from_capture = False
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

    @property
    def excluded_from_capture(self) -> bool:
        return self._excluded_from_capture

    def show_region(self, left: int, top: int, width: int, height: int) -> None:
        dpr = self.devicePixelRatioF() or 1.0
        lx = int(round(left / dpr))
        ly = int(round(top / dpr))
        lw = max(16, int(round(width / dpr)))
        lh = max(16, int(round(height / dpr)))
        self._label = f"{width}×{height}"
        self.setGeometry(lx, ly, lw, lh)
        self.show()
        self._excluded_from_capture = _exclude_from_capture(self)
        self.raise_()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(1, 1, -2, -2)
        painter.fillRect(rect, QColor(56, 189, 248, 16))
        pen = QPen(QColor("#38bdf8"), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawRect(rect)

        if self._label:
            painter.setFont(QFont("Sans Serif", 8, QFont.Weight.Bold))
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(self._label) + 10
            th = metrics.height() + 4
            # Small unobtrusive size chip in bottom-right corner
            pill = QRect(
                max(2, rect.right() - tw - 2),
                max(2, rect.bottom() - th - 2),
                tw,
                th,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 195))
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor("#bae6fd"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, self._label)
