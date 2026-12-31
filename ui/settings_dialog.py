"""Minimal dark-mode Settings dialog for ScreenTranslate (Windows EN -> VI)."""

from __future__ import annotations

from dataclasses import replace

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
)

from app.config import AppConfig


class SettingsDialog(QDialog):
    """Configures OCR backend, translator fallback, hotkeys, and text merging."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._base_config = config
        self.setWindowTitle("ScreenTranslate — Cài đặt (EN → VI)")
        self.setMinimumWidth(450)
        self.setStyleSheet(
            """
            QDialog { background-color: #18181b; color: #e4e4e7; }
            QLabel { color: #d4d4d8; font-size: 12px; }
            QComboBox, QLineEdit, QSpinBox {
                background-color: #27272f;
                color: #f4f4f5;
                border: 1px solid #3f3f4a;
                border-radius: 7px;
                padding: 5px 9px;
                font-size: 12px;
            }
            QComboBox:hover, QLineEdit:hover, QSpinBox:hover {
                border-color: #60a5fa;
            }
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
            QPushButton:hover { background-color: #343440; }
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

        self.hotkey_fixed_edit = QLineEdit(config.hotkey_fixed)
        form.addRow("Dịch theo vùng cố định:", self.hotkey_fixed_edit)

        self.hotkey_reselect_edit = QLineEdit(config.hotkey_reselect)
        form.addRow("Chọn lại vùng cố định:", self.hotkey_reselect_edit)

        self.hotkey_quick_edit = QLineEdit(config.hotkey_quick)
        form.addRow("Dịch nhanh (1 lần):", self.hotkey_quick_edit)

        self.upscale_spin = QSpinBox()
        self.upscale_spin.setRange(0, 4000)
        self.upscale_spin.setSingleStep(100)
        self.upscale_spin.setValue(config.upscale_min_width)
        form.addRow("Upscale PP-OCR (0 = tắt):", self.upscale_spin)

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
            hotkey_fixed=self.hotkey_fixed_edit.text().strip() or "<ctrl>+<shift>+d",
            hotkey_reselect=self.hotkey_reselect_edit.text().strip()
            or "<ctrl>+<shift>+s",
            hotkey_quick=self.hotkey_quick_edit.text().strip() or "<ctrl>+<shift>+q",
            upscale_min_width=self.upscale_spin.value(),
            merge_paragraphs=self.merge_para_chk.isChecked(),
            keep_on_top=self.keep_on_top_chk.isChecked(),
        ).normalized()
