"""Sleek frameless dark-mode popup card for one-off Quick Translate (EN -> VI)."""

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
from ui.layout_view import TranslationContentView


class ResultPopupWindow(QWidget):
    """Frameless dark card supporting auto-sizing, scrolling, and 2-column tables."""

    request_resnip = pyqtSignal()

    def __init__(self, keep_on_top: bool = True) -> None:
        super().__init__()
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
        self.card.setMinimumWidth(460)
        self.card.setMaximumWidth(760)
        outer.addWidget(self.card)

        self.setStyleSheet(
            """
            QFrame#popupCard {
                background-color: #1c1c21;
                border: 1px solid #32323c;
                border-radius: 14px;
            }
            QLabel#srcBadge {
                background-color: #27272f;
                color: #e4e4e7;
                border: 1px solid #3a3a46;
                border-radius: 11px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QLabel#dstBadge {
                background-color: #1d4ed8;
                color: #ffffff;
                border-radius: 11px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton#iconBtn {
                background: transparent;
                color: #a1a1aa;
                border: none;
                border-radius: 6px;
                padding: 4px 7px;
                font-size: 12px;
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
            QLabel#metaText { color: #71717a; font-size: 11px; }
            QFrame#divider {
                background-color: #2b2b34;
                max-height: 1px;
                min-height: 1px;
            }
            """
        )

        self._root = QVBoxLayout(self.card)
        self._root.setContentsMargins(14, 12, 14, 12)
        self._root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(6)
        src_badge = QLabel("Tiếng Anh")
        src_badge.setObjectName("srcBadge")
        arrow = QLabel("→")
        arrow.setStyleSheet("color: #71717a; font-size: 12px;")
        dst_badge = QLabel("Tiếng Việt")
        dst_badge.setObjectName("dstBadge")
        header.addWidget(src_badge)
        header.addWidget(arrow)
        header.addWidget(dst_badge)
        header.addStretch(1)

        self.btn_pin = QPushButton("📌")
        self.btn_pin.setObjectName("iconBtn")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(self._keep_on_top)
        self.btn_pin.setToolTip("Ghim cửa sổ luôn trên cùng")
        self.btn_pin.clicked.connect(
            lambda: self.set_keep_on_top(self.btn_pin.isChecked())
        )

        btn_close = QPushButton("✕")
        btn_close.setObjectName("iconBtn")
        btn_close.setToolTip("Đóng (Esc)")
        btn_close.clicked.connect(self.hide)

        header.addWidget(self.btn_pin)
        header.addWidget(btn_close)
        self._root.addLayout(header)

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
        self._root.addLayout(orig_hdr)

        self.orig_view = TranslationContentView(
            text_color="#a1a1aa", font_size=12, bold=False, max_height=220
        )
        self._root.addWidget(self.orig_view)

        self.char_count_label = QLabel("0 ký tự")
        self.char_count_label.setObjectName("metaText")
        self.char_count_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._root.addWidget(self.char_count_label)

        divider = QFrame()
        divider.setObjectName("divider")
        self._root.addWidget(divider)

        tr_hdr = QHBoxLayout()
        tr_lbl = QLabel("BẢN DỊCH")
        tr_lbl.setObjectName("sectionLbl")
        tr_hdr.addWidget(tr_lbl)
        tr_hdr.addStretch(1)
        self.btn_copy_tr = QPushButton("⧉ Copy")
        self.btn_copy_tr.setObjectName("iconBtn")
        self.btn_copy_tr.clicked.connect(self._copy_translated)
        tr_hdr.addWidget(self.btn_copy_tr)
        self._root.addLayout(tr_hdr)

        self.trans_view = TranslationContentView(
            text_color="#fafafa", font_size=14, bold=True, max_height=300
        )
        self._root.addWidget(self.trans_view)

        footer = QHBoxLayout()
        self.meta_label = QLabel("")
        self.meta_label.setObjectName("metaText")
        footer.addWidget(self.meta_label)
        footer.addStretch(1)

        btn_snip = QPushButton("Dịch nhanh khác")
        btn_snip.setObjectName("footerBtn")
        btn_snip.clicked.connect(self.request_resnip.emit)
        footer.addWidget(btn_snip)
        self._root.addLayout(footer)

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._keep_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def set_keep_on_top(self, value: bool) -> None:
        self._keep_on_top = value
        self.btn_pin.setChecked(value)
        was_visible = self.isVisible()
        self._apply_window_flags()
        if was_visible:
            self.show()

    def _copy_translated(self) -> None:
        QApplication.clipboard().setText(self._raw_translated)
        self.btn_copy_tr.setText("✓ Đã copy")

    def display_result(self, result: PipelineResult) -> None:
        self._raw_original = result.raw_original
        self._raw_translated = result.raw_translated
        self.btn_copy_tr.setText("⧉ Copy")

        self.orig_view.set_rows(
            result.columns, result.original_rows, result.raw_original
        )
        self.trans_view.set_rows(
            result.columns, result.translated_rows, result.raw_translated
        )
        self.char_count_label.setText(f"{len(result.raw_original)} ký tự")
        col_tag = " · 2 cột" if result.columns >= 2 else ""
        self.meta_label.setText(
            f"{result.ocr_engine} {result.ocr_sec:.2f}s · {result.translator_engine} {result.translate_sec:.2f}s{col_tag}"
        )

        self._root.activate()
        self.card.adjustSize()
        self.adjustSize()
        self.resize(self.sizeHint())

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
