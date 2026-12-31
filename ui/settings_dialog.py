"""Modern dark-mode Settings dialog with interactive Hotkey Recorder."""

from __future__ import annotations

from dataclasses import replace

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
)

from app.config import AppConfig


def format_hotkey_display(hotkey: str) -> str:
    """Convert pynput format '<alt>+<shift>+d' into 'Alt+Shift+D'."""
    parts = [p.strip() for p in (hotkey or "").split("+") if p.strip()]
    pretty = []
    for part in parts:
        cleaned = part.strip("<>").lower()
        if cleaned in ("ctrl", "control"):
            pretty.append("Ctrl")
        elif cleaned == "alt":
            pretty.append("Alt")
        elif cleaned == "shift":
            pretty.append("Shift")
        elif cleaned in ("cmd", "win", "meta"):
            pretty.append("Win")
        else:
            pretty.append(cleaned.upper() if len(cleaned) == 1 else cleaned.title())
    return "+".join(pretty)


class HotkeyRecorderButton(QPushButton):
    """Click to record a key combination directly without typing '<alt>+<shift>+d'."""

    def __init__(self, initial_hotkey: str, parent=None) -> None:
        super().__init__(parent)
        self._hotkey = initial_hotkey
        self._recording = False
        self.setCheckable(True)
        self.setToolTip("Nhấp vào rồi nhấn tổ hợp phím mới (Esc để hủy)")
        self.clicked.connect(self._start_recording)
        self._refresh_label()

    def hotkey(self) -> str:
        return self._hotkey

    def _refresh_label(self) -> None:
        if self._recording:
            self.setText("Nhấn tổ hợp phím... (Esc hủy)")
        else:
            self.setText(format_hotkey_display(self._hotkey))

    def _start_recording(self) -> None:
        self._recording = True
        self.setChecked(True)
        self.setFocus()
        self._refresh_label()

    def _finish(self, new_hotkey: str | None = None) -> None:
        if new_hotkey:
            self._hotkey = new_hotkey
        self._recording = False
        self.setChecked(False)
        self._refresh_label()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._recording:
            super().keyPressEvent(event)
            return

        key = event.key()
        if key == Qt.Key.Key_Escape:
            self._finish(None)
            return

        # Ignore lone modifier presses until a main key is hit
        if key in (
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
            Qt.Key.Key_AltGr,
        ):
            return

        mods = event.modifiers()
        tokens = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            tokens.append("<ctrl>")
        if mods & Qt.KeyboardModifier.AltModifier:
            tokens.append("<alt>")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            tokens.append("<shift>")

        if not tokens:
            # Require at least one modifier key to avoid breaking normal typing
            return

        if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            tokens.append(chr(key).lower())
        elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            tokens.append(chr(key))
        elif Qt.Key.Key_F1 <= key <= Qt.Key.Key_F12:
            tokens.append(f"<f{key - Qt.Key.Key_F1 + 1}>")
        else:
            text = event.text().strip().lower()
            if not text:
                return
            tokens.append(text)

        self._finish("+".join(tokens))

    def focusOutEvent(self, event) -> None:
        if self._recording:
            self._finish(None)
        super().focusOutEvent(event)


class SettingsDialog(QDialog):
    """Streamlined dark-mode settings without manual hotkey syntax or upscale knob."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._base_config = config
        self.setWindowTitle("ScreenTranslate — Cài đặt (EN → VI)")
        self.setMinimumWidth(460)
        self.setStyleSheet(
            """
            QDialog { background-color: #18181b; color: #e4e4e7; }
            QLabel { color: #d4d4d8; font-size: 12px; }
            QComboBox, QLineEdit {
                background-color: #27272f;
                color: #f4f4f5;
                border: 1px solid #3f3f4a;
                border-radius: 7px;
                padding: 5px 9px;
                font-size: 12px;
            }
            QComboBox:hover, QLineEdit:hover { border-color: #60a5fa; }
            QCheckBox { color: #e4e4e7; font-size: 12px; spacing: 8px; }
            QPushButton {
                background-color: #27272f;
                color: #f4f4f5;
                border: 1px solid #3f3f4a;
                border-radius: 7px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #343440; border-color: #60a5fa; }
            QPushButton:checked {
                background-color: #1d4ed8;
                border-color: #60a5fa;
                color: #ffffff;
            }
            """
        )

        form = QFormLayout(self)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)

        self.ocr_combo = QComboBox()
        self.ocr_combo.addItem("Tự động (Windows OCR → dự phòng PP-OCR ONNX)", "auto")
        self.ocr_combo.addItem("PP-OCR ONNX (tốt cho font game cách điệu)", "rapidocr")
        self.ocr_combo.addItem(
            "Server ReadInvoice-Offline (127.0.0.1:8765)", "readinvoice_server"
        )
        ocr_idx = {"auto": 0, "rapidocr": 1, "readinvoice_server": 2}.get(
            config.ocr_backend, 0
        )
        self.ocr_combo.setCurrentIndex(ocr_idx)
        form.addRow("Nguồn OCR:", self.ocr_combo)

        self.translator_combo = QComboBox()
        self.translator_combo.addItem("Google Translate (khuyên dùng, nhanh)", "google")
        self.translator_combo.addItem("Microsoft Edge (dự phòng Google)", "edge")
        self.translator_combo.setCurrentIndex(
            0 if config.translator_backend == "google" else 1
        )
        form.addRow("Công cụ dịch:", self.translator_combo)

        self.server_url_edit = QLineEdit(config.readinvoice_server_url)
        form.addRow("URL ReadInvoice server:", self.server_url_edit)

        self.hotkey_fixed_btn = HotkeyRecorderButton(config.hotkey_fixed)
        form.addRow("Dịch theo vùng cố định:", self.hotkey_fixed_btn)

        self.hotkey_reselect_btn = HotkeyRecorderButton(config.hotkey_reselect)
        form.addRow("Chọn lại vùng cố định:", self.hotkey_reselect_btn)

        self.hotkey_quick_btn = HotkeyRecorderButton(config.hotkey_quick)
        form.addRow("Dịch nhanh (1 lần):", self.hotkey_quick_btn)

        self.merge_para_chk = QCheckBox("Gộp dòng xuống hàng thành đoạn")
        self.merge_para_chk.setChecked(config.merge_paragraphs)
        form.addRow("", self.merge_para_chk)

        self.keep_on_top_chk = QCheckBox("Luôn giữ cửa sổ dịch trên cùng")
        self.keep_on_top_chk.setChecked(config.keep_on_top)
        form.addRow("", self.keep_on_top_chk)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def to_config(self) -> AppConfig:
        return replace(
            self._base_config,
            direction="en-vi",
            ocr_backend=self.ocr_combo.currentData(),
            translator_backend=self.translator_combo.currentData(),
            readinvoice_server_url=self.server_url_edit.text().strip(),
            hotkey_fixed=self.hotkey_fixed_btn.hotkey(),
            hotkey_reselect=self.hotkey_reselect_btn.hotkey(),
            hotkey_quick=self.hotkey_quick_btn.hotkey(),
            merge_paragraphs=self.merge_para_chk.isChecked(),
            keep_on_top=self.keep_on_top_chk.isChecked(),
        ).normalized()
