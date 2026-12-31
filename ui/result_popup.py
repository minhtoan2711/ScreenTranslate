"""Sleek frameless dark-mode floating popup card modeled after modern screen translators."""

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
from translator.base import TranslatorBase


class ResultPopupWindow(QWidget):
    """Frameless dark card with muted original text, bold translation, copy buttons, and pin."""

    request_overlay = pyqtSignal()
    request_swap = pyqtSignal()
    request_resnip = pyqtSignal()

    def __init__(self, translator: TranslatorBase, keep_on_top: bool = True) -> None:
        super().__init__()
        self.translator = translator
        self._direction = "en-vi"
        self._keep_on_top = keep_on_top
        self._raw_original = ""
        self._raw_translated = ""
        self._drag_offset: QPoint | None = None

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._apply_window_flags()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame(self)
        self.card.setObjectName("popupCard")
        self.card.setMinimumWidth(420)
        self.card.setMaximumWidth(620)
        outer.addWidget(self.card)

        self.setStyleSheet(
            """
            QFrame#popupCard {
                background-color: #1c1c21;
                border: 1px solid #32323c;
                border-radius: 14px;
            }
            QPushButton#srcPill {
                background-color: #27272f;
                color: #e4e4e7;
                border: 1px solid #3a3a46;
                border-radius: 12px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton#dstPill {
                background-color: #1d4ed8;
                color: #ffffff;
                border: 1px solid #3b82f6;
                border-radius: 12px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton#srcPill:hover { background-color: #32323c; }
            QPushButton#dstPill:hover { background-color: #2563eb; }
            QPushButton#iconBtn {
                background: transparent;
                color: #a1a1aa;
                border: none;
                border-radius: 6px;
                padding: 4px 7px;
                font-size: 13px;
            }
            QPushButton#iconBtn:hover {
                background-color: #2a2a33;
                color: #f4f4f5;
            }
            QPushButton#iconBtn:checked {
                color: #60a5fa;
                background-color: #1e293b;
            }
            QPushButton#footerBtn {
                background-color: #27272f;
                color: #d4d4d8;
                border: 1px solid #3a3a46;
                border-radius: 7px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton#footerBtn:hover {
                background-color: #343440;
                color: #ffffff;
            }
            QLabel#sectionLbl {
                color: #71717a;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 0.6px;
            }
            QLabel#origText {
                color: #a1a1aa;
                font-size: 12.5px;
            }
            QLabel#transText {
                color: #fafafa;
                font-size: 14px;
                font-weight: 700;
            }
            QLabel#metaText {
                color: #71717a;
                font-size: 11px;
            }
            QFrame#divider {
                background-color: #2b2b34;
                max-height: 1px;
                min-height: 1px;
            }
            """
        )

        root = QVBoxLayout(self.card)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Header
        header = QHBoxLayout()
        header.setSpacing(6)

        self.src_pill = QPushButton("Tiếng Anh")
        self.src_pill.setObjectName("srcPill")
        self.src_pill.setToolTip("Nhấn để đảo hướng dịch EN ↔ VI")
        self.src_pill.clicked.connect(self.request_swap.emit)

        arrow = QLabel("→")
        arrow.setStyleSheet("color: #71717a; font-size: 12px;")

        self.dst_pill = QPushButton("Tiếng Việt")
        self.dst_pill.setObjectName("dstPill")
        self.dst_pill.setToolTip("Nhấn để đảo hướng dịch EN ↔ VI")
        self.dst_pill.clicked.connect(self.request_swap.emit)

        header.addWidget(self.src_pill)
        header.addWidget(arrow)
        header.addWidget(self.dst_pill)
        header.addStretch(1)

        self.btn_pin = QPushButton("📌")
        self.btn_pin.setObjectName("iconBtn")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(self._keep_on_top)
        self.btn_pin.setToolTip("Ghim cửa sổ luôn trên cùng")
        self.btn_pin.clicked.connect(self._toggle_pin)

        btn_close = QPushButton("✕")
        btn_close.setObjectName("iconBtn")
        btn_close.setToolTip("Đóng (Esc)")
        btn_close.clicked.connect(self.hide)

        header.addWidget(self.btn_pin)
        header.addWidget(btn_close)
        root.addLayout(header)

        # Original section
        orig_hdr = QHBoxLayout()
        orig_lbl = QLabel("BẢN GỐC")
        orig_lbl.setObjectName("sectionLbl")
        orig_hdr.addWidget(orig_lbl)
        orig_hdr.addStretch(1)
        btn_copy_orig = QPushButton("⧉")
        btn_copy_orig.setObjectName("iconBtn")
        btn_copy_orig.setToolTip("Copy bản gốc")
        btn_copy_orig.clicked.connect(
            lambda: QApplication.clipboard().setText(self._raw_original)
        )
        orig_hdr.addWidget(btn_copy_orig)
        root.addLayout(orig_hdr)

        self.orig_label = QLabel("")
        self.orig_label.setObjectName("origText")
        self.orig_label.setWordWrap(True)
        self.orig_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        root.addWidget(self.orig_label)

        self.char_count_label = QLabel("0 ký tự")
        self.char_count_label.setObjectName("metaText")
        self.char_count_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        root.addWidget(self.char_count_label)

        divider = QFrame()
        divider.setObjectName("divider")
        root.addWidget(divider)

        # Translation section
        tr_hdr = QHBoxLayout()
        tr_lbl = QLabel("BẢN DỊCH")
        tr_lbl.setObjectName("sectionLbl")
        tr_hdr.addWidget(tr_lbl)
        tr_hdr.addStretch(1)
        self.btn_copy_tr = QPushButton("⧉ Copy")
        self.btn_copy_tr.setObjectName("iconBtn")
        self.btn_copy_tr.setToolTip("Copy bản dịch")
        self.btn_copy_tr.clicked.connect(self._copy_translated)
        tr_hdr.addWidget(self.btn_copy_tr)
        root.addLayout(tr_hdr)

        self.trans_label = QLabel("")
        self.trans_label.setObjectName("transText")
        self.trans_label.setWordWrap(True)
        self.trans_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        root.addWidget(self.trans_label)

        # Footer
        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.meta_label = QLabel("PP-OCR ONNX")
        self.meta_label.setObjectName("metaText")
        footer.addWidget(self.meta_label)
        footer.addStretch(1)

        btn_overlay = QPushButton("Overlay")
        btn_overlay.setObjectName("footerBtn")
        btn_overlay.clicked.connect(self.request_overlay.emit)

        btn_snip = QPushButton("Chụp mới")
        btn_snip.setObjectName("footerBtn")
        btn_snip.clicked.connect(self.request_resnip.emit)

        footer.addWidget(btn_overlay)
        footer.addWidget(btn_snip)
        root.addLayout(footer)

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._keep_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def _toggle_pin(self) -> None:
        self.set_keep_on_top(self.btn_pin.isChecked())

    def set_keep_on_top(self, value: bool) -> None:
        self._keep_on_top = value
        if hasattr(self, "btn_pin"):
            self.btn_pin.setChecked(value)
        was_visible = self.isVisible()
        self._apply_window_flags()
        if was_visible:
            self.show()

    def _copy_translated(self) -> None:
        QApplication.clipboard().setText(self._raw_translated)
        self.btn_copy_tr.setText("✓ Đã copy")

    def display_result(self, result: PipelineResult) -> None:
        self._direction = result.direction
        self._raw_original = result.raw_original
        self._raw_translated = result.raw_translated
        self.btn_copy_tr.setText("⧉ Copy")

        if result.direction == "en-vi":
            self.src_pill.setText("Tiếng Anh")
            self.dst_pill.setText("Tiếng Việt")
        else:
            self.src_pill.setText("Tiếng Việt")
            self.dst_pill.setText("Tiếng Anh")

        self.orig_label.setText(result.raw_original)
        self.trans_label.setText(result.raw_translated)
        self.char_count_label.setText(f"{len(result.raw_original)} ký tự")
        self.meta_label.setText(f"{result.engine} · {result.elapsed_sec}s")
        self.adjustSize()

        if result.screen_rect is not None:
            left, top, _, height = result.screen_rect
            dpr = self.devicePixelRatioF() or 1.0
            x = int(round(left / dpr))
            y = int(round((top + height) / dpr)) + 10
            screen = QApplication.primaryScreen()
            if screen is not None:
                geo = screen.availableGeometry()
                if y + self.height() > geo.bottom():
                    y = max(geo.top() + 8, int(round(top / dpr)) - self.height() - 10)
                if x + self.width() > geo.right():
                    x = max(geo.left() + 8, geo.right() - self.width() - 8)
            self.move(x, y)

        self.show()
        self.raise_()
        self.activateWindow()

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
