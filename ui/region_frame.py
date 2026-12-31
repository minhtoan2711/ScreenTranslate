"""Translucent dashed border preview marking the pinned game translation region."""

from __future__ import annotations

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class RegionFrameOverlay(QWidget):
    """Non-interactive visual frame showing where `saved_region` sits on screen."""

    def __init__(self) -> None:
        super().__init__()
        self._label = ""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

    def show_region(self, left: int, top: int, width: int, height: int) -> None:
        dpr = self.devicePixelRatioF() or 1.0
        lx = int(round(left / dpr))
        ly = int(round(top / dpr))
        lw = max(16, int(round(width / dpr)))
        lh = max(16, int(round(height / dpr)))
        self._label = f"Vùng dịch cố định ({width}×{height})"
        self.setGeometry(lx, ly, lw, lh)
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(1, 1, -2, -2)
        painter.fillRect(rect, QColor(56, 189, 248, 22))
        pen = QPen(QColor("#38bdf8"), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawRect(rect)

        if self._label:
            painter.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(self._label) + 12
            th = metrics.height() + 4
            pill = QRect(4, 4, min(tw, max(40, rect.width() - 8)), th)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 210))
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor("#e0f2fe"))
            painter.drawText(
                pill, Qt.AlignmentFlag.AlignCenter, self._label
            )
