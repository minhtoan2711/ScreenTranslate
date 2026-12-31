"""Side-by-side popup window showing original OCR text and offline translation."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.workers import PipelineResult
from translator.base import TranslatorBase


class ResultPopupWindow(QWidget):
    """Editable Original | Translated popup window with copy and re-translate actions."""

    request_overlay = pyqtSignal()
    request_swap = pyqtSignal()
    request_resnip = pyqtSignal()

    def __init__(self, translator: TranslatorBase, keep_on_top: bool = True) -> None:
        super().__init__()
        self.translator = translator
        self._direction = "en-vi"
        self._keep_on_top = keep_on_top
        self.setWindowTitle("ScreenTranslate — Kết quả dịch")
        self.resize(760, 420)
        self._apply_window_flags()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        self.meta_label = QLabel("EN → VI")
        header.addWidget(self.meta_label)
        header.addStretch(1)

        btn_swap = QPushButton("Đổi EN ↔ VI")
        btn_swap.clicked.connect(self.request_swap.emit)
        btn_retranslate = QPushButton("Dịch lại văn bản")
        btn_retranslate.clicked.connect(self._retranslate_edited)
        btn_overlay = QPushButton("Xem Overlay")
        btn_overlay.clicked.connect(self.request_overlay.emit)
        btn_snip = QPushButton("Chụp mới")
        btn_snip.clicked.connect(self.request_resnip.emit)

        for b in (btn_swap, btn_retranslate, btn_overlay, btn_snip):
            header.addWidget(b)
        root.addLayout(header)

        panes = QHBoxLayout()
        left_col = QVBoxLayout()
        left_col.addWidget(QLabel("Văn bản gốc (có thể sửa):"))
        self.original_edit = QTextEdit()
        left_col.addWidget(self.original_edit)

        right_col = QVBoxLayout()
        right_col.addWidget(QLabel("Bản dịch (offline):"))
        self.translated_edit = QTextEdit()
        self.translated_edit.setReadOnly(True)
        right_col.addWidget(self.translated_edit)

        panes.addLayout(left_col, 1)
        panes.addLayout(right_col, 1)
        root.addLayout(panes, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        btn_copy_orig = QPushButton("Copy gốc")
        btn_copy_orig.clicked.connect(
            lambda: QApplication.clipboard().setText(self.original_edit.toPlainText())
        )
        btn_copy_tr = QPushButton("Copy bản dịch")
        btn_copy_tr.clicked.connect(
            lambda: QApplication.clipboard().setText(self.translated_edit.toPlainText())
        )
        btn_close = QPushButton("Đóng")
        btn_close.clicked.connect(self.hide)
        footer.addWidget(btn_copy_orig)
        footer.addWidget(btn_copy_tr)
        footer.addWidget(btn_close)
        root.addLayout(footer)

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.Window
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
        self._direction = result.direction
        label = "EN → VI" if result.direction == "en-vi" else "VI → EN"
        self.meta_label.setText(
            f"{label} • {len(result.lines)} dòng • {result.engine} ({result.elapsed_sec}s)"
        )
        self.original_edit.setPlainText(result.raw_original)
        self.translated_edit.setPlainText(result.raw_translated)
        self.show()
        self.raise_()
        self.activateWindow()

    def _retranslate_edited(self) -> None:
        src, dst = self._direction.split("-", 1)
        lines = self.original_edit.toPlainText().splitlines()
        try:
            translated = self.translator.translate_lines(lines, source=src, target=dst)
        except Exception as exc:
            QMessageBox.warning(self, "Lỗi dịch", str(exc))
            return
        self.translated_edit.setPlainText("\n".join(translated))

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
