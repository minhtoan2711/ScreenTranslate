"""Floating overlay window rendering translated text pills over the captured image."""

from __future__ import annotations

from typing import List

from PIL import Image
from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from app.workers import PipelineResult, TranslatedLine


def _pil_to_pixmap(img: Image.Image) -> QPixmap:
    rgb = img.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(
        data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888
    )
    return QPixmap.fromImage(qimg.copy())


class _OverlayCanvas(QWidget):
    """Paints the captured image and semi-opaque translated text boxes."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pixmap: QPixmap | None = None
        self._lines: List[TranslatedLine] = []
        self._hit_rects: List[tuple[QRect, TranslatedLine]] = []
        self.setMouseTracking(True)

    def set_content(self, pixmap: QPixmap, lines: List[TranslatedLine]) -> None:
        self._pixmap = pixmap
        self._lines = lines
        self.setMinimumSize(pixmap.size())
        self.resize(pixmap.size())
        self.update()

    def paintEvent(self, _event) -> None:
        if self._pixmap is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(0, 0, self._pixmap)

        self._hit_rects = []
        for line in self._lines:
            x1, y1, x2, y2 = line.bbox
            if x2 <= x1 or y2 <= y1:
                continue
            box_h = max(18, y2 - y1)
            font_size = max(9, min(22, int(box_h * 0.62)))
            font = QFont("Sans Serif", font_size, QFont.Weight.DemiBold)
            painter.setFont(font)

            metrics = painter.fontMetrics()
            text_w = metrics.horizontalAdvance(line.translated) + 12
            rect_w = max(x2 - x1 + 6, text_w)
            rect_h = max(box_h + 4, metrics.height() + 6)
            rect = QRect(max(0, x1 - 3), max(0, y1 - 2), rect_w, rect_h)
            if rect.right() > self.width():
                rect.moveRight(self.width())
            if rect.bottom() > self.height():
                rect.moveBottom(self.height())

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 228))
            painter.drawRoundedRect(rect, 5, 5)
            painter.setPen(QColor("#f8fafc"))
            painter.drawText(
                rect.adjusted(6, 0, -6, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                line.translated,
            )
            self._hit_rects.append((rect, line))

    def mouseMoveEvent(self, event) -> None:
        pos = event.position().toPoint()
        for rect, line in self._hit_rects:
            if rect.contains(pos):
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"Gốc: {line.original}",
                    self,
                    rect,
                )
                return
        QToolTip.hideText()


class ResultOverlayWindow(QWidget):
    """Draggable frameless card showing the translated screenshot overlay."""

    request_popup = pyqtSignal()
    request_swap = pyqtSignal()
    request_resnip = pyqtSignal()

    def __init__(self, keep_on_top: bool = True) -> None:
        super().__init__()
        self._drag_offset: QPoint | None = None
        self._raw_translated = ""
        self._keep_on_top = keep_on_top
        self._apply_window_flags()

        self.setStyleSheet(
            """
            QWidget#overlayRoot {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 10px;
            }
            QPushButton {
                background: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
            }
            QPushButton:hover { background: #334155; }
            QLabel#metaLabel { color: #94a3b8; font-size: 11px; padding-left: 4px; }
            """
        )
        self.setObjectName("overlayRoot")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.meta_label = QLabel("EN → VI")
        self.meta_label.setObjectName("metaLabel")
        bar.addWidget(self.meta_label)
        bar.addStretch(1)

        btn_copy = QPushButton("Copy")
        btn_copy.clicked.connect(self._copy_all)
        btn_swap = QPushButton("Đổi EN↔VI")
        btn_swap.clicked.connect(self.request_swap.emit)
        btn_popup = QPushButton("Popup")
        btn_popup.clicked.connect(self.request_popup.emit)
        btn_snip = QPushButton("Chụp lại")
        btn_snip.clicked.connect(self.request_resnip.emit)
        btn_close = QPushButton("✕")
        btn_close.clicked.connect(self.hide)

        for b in (btn_copy, btn_swap, btn_popup, btn_snip, btn_close):
            bar.addWidget(b)
        layout.addLayout(bar)

        self.canvas = _OverlayCanvas(self)
        layout.addWidget(self.canvas)

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._keep_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def set_keep_on_top(self, value: bool) -> None:
        self._keep_on_top = value
        was_visible = self.isVisible()
        self._apply_window_flags()
        if was_visible:
            self.show()

    def display_result(self, result: PipelineResult) -> None:
        self._raw_translated = result.raw_translated
        label = "EN → VI" if result.direction == "en-vi" else "VI → EN"
        self.meta_label.setText(
            f"{label} • {len(result.lines)} dòng • {result.engine} ({result.elapsed_sec}s)"
        )
        pixmap = _pil_to_pixmap(result.image)
        self.canvas.set_content(pixmap, result.lines)
        self.adjustSize()

        if result.screen_rect is not None:
            left, top, _, _ = result.screen_rect
            dpr = self.devicePixelRatioF() or 1.0
            self.move(int(round(left / dpr)), max(0, int(round(top / dpr)) - 40))

        self.show()
        self.raise_()
        self.activateWindow()

    def _copy_all(self) -> None:
        QApplication.clipboard().setText(self._raw_translated)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, _event) -> None:
        self._drag_offset = None

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
