"""Unified frameless dark-mode floating bar + attached translation result card."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.workers import PipelineResult


class FloatingToolbar(QWidget):
    """Single cohesive window for Fixed-Region Translation (EN -> VI).

    Top bar: ⋮⋮ | ⌖ Vùng (S) | ▶ Dịch (D) | Gốc | Viền | ⧉ Copy | ✕
    Below:   (optional original text) + bold Vietnamese translation + status meta
    """

    request_reselect = pyqtSignal()
    request_translate = pyqtSignal()
    request_toggle_original = pyqtSignal(bool)
    request_toggle_frame = pyqtSignal()
    request_close_all = pyqtSignal()

    def __init__(self, show_original: bool = True) -> None:
        super().__init__()
        self._drag_offset: QPoint | None = None
        self._raw_translated = ""
        self._show_original = show_original

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame(self)
        self.card.setObjectName("fixedCard")
        self.card.setMinimumWidth(420)
        self.card.setMaximumWidth(680)
        outer.addWidget(self.card)

        self.setStyleSheet(
            """
            QFrame#fixedCard {
                background-color: rgba(24, 24, 28, 242);
                border: 1px solid #353540;
                border-radius: 14px;
            }
            QPushButton {
                background: transparent;
                color: #e4e4e7;
                border: none;
                border-radius: 8px;
                padding: 5px 9px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #2e2e38;
                color: #ffffff;
            }
            QPushButton:checked {
                background-color: #1e3a5f;
                color: #93c5fd;
            }
            QPushButton:disabled { color: #52525b; }
            QPushButton#primaryBtn {
                background-color: #1d4ed8;
                color: #ffffff;
            }
            QPushButton#primaryBtn:hover { background-color: #2563eb; }
            QPushButton#primaryBtn:disabled {
                background-color: #27272f;
                color: #52525b;
            }
            QFrame#divider {
                background-color: #2e2e38;
                max-height: 1px;
                min-height: 1px;
            }
            QLabel#origLabel {
                color: #a1a1aa;
                font-size: 12px;
            }
            QLabel#transLabel {
                color: #fafafa;
                font-size: 14px;
                font-weight: 700;
            }
            QLabel#metaLabel {
                color: #71717a;
                font-size: 11px;
            }
            """
        )

        root = QVBoxLayout(self.card)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(8)

        # Top control pill bar
        bar = QHBoxLayout()
        bar.setSpacing(4)

        grip = QLabel("⋮⋮")
        grip.setStyleSheet("color: #71717a; font-size: 13px; padding: 0 3px;")
        bar.addWidget(grip)

        self.btn_reselect = QPushButton("⌖ Vùng")
        self.btn_reselect.setToolTip("Chọn lại vùng dịch cố định (Ctrl+Shift+S)")
        self.btn_reselect.clicked.connect(self.request_reselect.emit)
        bar.addWidget(self.btn_reselect)

        self.btn_translate = QPushButton("▶ Dịch")
        self.btn_translate.setObjectName("primaryBtn")
        self.btn_translate.setToolTip("Dịch lại vùng cố định (Ctrl+Shift+D)")
        self.btn_translate.clicked.connect(self.request_translate.emit)
        bar.addWidget(self.btn_translate)

        self.btn_orig = QPushButton("Gốc")
        self.btn_orig.setCheckable(True)
        self.btn_orig.setChecked(show_original)
        self.btn_orig.setToolTip("Bật/tắt hiển thị văn bản gốc")
        self.btn_orig.clicked.connect(self._on_toggle_original)
        bar.addWidget(self.btn_orig)

        self.btn_frame = QPushButton("▢ Viền")
        self.btn_frame.setCheckable(True)
        self.btn_frame.setToolTip("Hiện/ẩn viền vùng dịch cố định")
        self.btn_frame.clicked.connect(self.request_toggle_frame.emit)
        bar.addWidget(self.btn_frame)

        self.btn_copy = QPushButton("⧉ Copy")
        self.btn_copy.setToolTip("Copy bản dịch")
        self.btn_copy.clicked.connect(self._copy_translated)
        bar.addWidget(self.btn_copy)

        bar.addStretch(1)

        btn_close = QPushButton("✕")
        btn_close.setToolTip("Tắt thanh nổi và vùng dịch cố định")
        btn_close.setFixedWidth(28)
        btn_close.clicked.connect(self.request_close_all.emit)
        bar.addWidget(btn_close)

        root.addLayout(bar)

        # Divider + attached result area
        self.divider = QFrame()
        self.divider.setObjectName("divider")
        root.addWidget(self.divider)

        self.orig_label = QLabel("")
        self.orig_label.setObjectName("origLabel")
        self.orig_label.setWordWrap(True)
        self.orig_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        root.addWidget(self.orig_label)

        self.trans_label = QLabel("Chọn vùng cố định để bắt đầu dịch (EN → VI)")
        self.trans_label.setObjectName("transLabel")
        self.trans_label.setWordWrap(True)
        self.trans_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        root.addWidget(self.trans_label)

        self.meta_label = QLabel("Ctrl+Shift+D: dịch lại · Ctrl+Shift+S: chọn lại vùng")
        self.meta_label.setObjectName("metaLabel")
        root.addWidget(self.meta_label)

        self._apply_original_visibility()
        self.adjustSize()
        self.move(60, 60)

    def _on_toggle_original(self) -> None:
        self._show_original = self.btn_orig.isChecked()
        self._apply_original_visibility()
        self.request_toggle_original.emit(self._show_original)
        self.adjustSize()

    def _apply_original_visibility(self) -> None:
        has_text = bool(self.orig_label.text().strip())
        self.orig_label.setVisible(self._show_original and has_text)

    def _copy_translated(self) -> None:
        if not self._raw_translated:
            return
        QApplication.clipboard().setText(self._raw_translated)
        self.btn_copy.setText("✓ Đã copy")

    def set_frame_checked(self, checked: bool) -> None:
        self.btn_frame.setChecked(checked)

    def set_has_region(self, has_region: bool) -> None:
        self.btn_translate.setEnabled(has_region)
        self.btn_frame.setEnabled(has_region)

    def set_status(self, text: str) -> None:
        self.meta_label.setText(text)
        self.adjustSize()

    def display_result(self, result: PipelineResult, cached: bool = False) -> None:
        self._raw_translated = result.raw_translated
        self.btn_copy.setText("⧉ Copy")
        if not result.lines:
            self.orig_label.setText("")
            self.trans_label.setText("Không phát hiện văn bản trong vùng chọn.")
            self.meta_label.setText(f"{result.ocr_engine} · {result.elapsed_sec}s")
            self._apply_original_visibility()
            self.adjustSize()
            return

        self.orig_label.setText(result.raw_original)
        self.trans_label.setText(result.raw_translated)
        tag = (
            "0ms (không đổi)"
            if cached
            else f"{result.ocr_engine} {result.ocr_sec:.2f}s · {result.translator_engine} {result.translate_sec:.2f}s"
        )
        self.meta_label.setText(tag)
        self._apply_original_visibility()
        self.adjustSize()

    def reset_view(self) -> None:
        self._raw_translated = ""
        self.orig_label.setText("")
        self.trans_label.setText("Chọn vùng cố định để bắt đầu dịch (EN → VI)")
        self.meta_label.setText("Ctrl+Shift+D: dịch lại · Ctrl+Shift+S: chọn lại vùng")
        self.btn_copy.setText("⧉ Copy")
        self.btn_frame.setChecked(False)
        self._apply_original_visibility()
        self.adjustSize()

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
