"""Frameless fullscreen region-snipping overlay."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class SnipOverlay(QWidget):
    """Lets the user drag a rectangle across any connected screen to translate."""

    region_selected = pyqtSignal(int, int, int, int)  # left, top, width, height

    def __init__(self) -> None:
        super().__init__()
        self._origin: QPoint | None = None
        self._current: QPoint | None = None
        self._direction_label = "EN → VI"
        self._hint: str | None = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)

    def begin(self, direction_label: str, hint: str | None = None) -> None:
        self._direction_label = direction_label
        self._hint = hint
        self._origin = None
        self._current = None

        total = QRect()
        for screen in QGuiApplication.screens():
            total = total.united(screen.geometry())
        if not total.isValid():
            total = QRect(0, 0, 1920, 1080)
        self.setGeometry(total)
        self.show()
        self.activateWindow()
        self.raise_()

    def _selection_rect(self) -> QRect:
        if self._origin is None or self._current is None:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.hide()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._origin is None:
            return
        self._current = event.position().toPoint()
        rect = self._selection_rect()
        self.hide()
        self._origin = None
        self._current = None

        if rect.width() < 8 or rect.height() < 8:
            return

        top_left = self.mapToGlobal(rect.topLeft())
        dpr = self.devicePixelRatioF() or 1.0
        self.region_selected.emit(
            int(round(top_left.x() * dpr)),
            int(round(top_left.y() * dpr)),
            int(round(rect.width() * dpr)),
            int(round(rect.height() * dpr)),
        )

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(15, 23, 42, 110))

        rect = self._selection_rect()
        if rect.isValid() and rect.width() > 1 and rect.height() > 1:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_SourceOver
            )
            painter.setPen(QPen(QColor("#38bdf8"), 2))
            painter.drawRect(rect)

            badge_text = f"{rect.width()} × {rect.height()} px  •  {self._direction_label}"
            painter.setFont(QFont("Sans Serif", 10, QFont.Weight.Bold))
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(badge_text) + 16
            th = metrics.height() + 8
            bx = rect.left()
            by = rect.top() - th - 6
            if by < 8:
                by = rect.bottom() + 6
            badge = QRect(bx, by, tw, th)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 225))
            painter.drawRoundedRect(badge, 6, 6)
            painter.setPen(QColor("#f8fafc"))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, badge_text)
        else:
            hint = (
                self._hint
                or f"Kéo chuột chọn vùng cần dịch ({self._direction_label}) • Esc để hủy"
            )
            painter.setFont(QFont("Sans Serif", 11, QFont.Weight.DemiBold))
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(hint) + 28
            th = metrics.height() + 14
            center = self.rect().center()
            pill = QRect(center.x() - tw // 2, 32, tw, th)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 220))
            painter.drawRoundedRect(pill, 10, 10)
            painter.setPen(QColor("#e2e8f0"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, hint)
