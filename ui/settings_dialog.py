"""Modern dark-mode Settings dialog for ScreenTranslate."""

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
    """Dark-mode dialog for direction, display mode, OCR, translator, and hotkeys."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._base_config = config
        self.setWindowTitle("ScreenTranslate — Cài đặt")
        self.setMinimumWidth(460)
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

        self.direction_combo = QComboBox()
        self.direction_combo.addItem("English → Tiếng Việt (EN → VI)", "en-vi")
        self.direction_combo.addItem("Tiếng Việt → English (VI → EN)", "vi-en")
        self.direction_combo.setCurrentIndex(
            0 if config.direction == "en-vi" else 1
        )
        form.addRow("Hướng dịch:", self.direction_combo)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Popup Card (Dark Mode, gọn rõ)", "popup")
        self.mode_combo.addItem("Overlay (dịch đè lên ảnh)", "overlay")
        self.mode_combo.setCurrentIndex(
            0 if config.display_mode == "popup" else 1
        )
        form.addRow("Chế độ hiển thị:", self.mode_combo)

        self.ocr_combo = QComboBox()
        self.ocr_combo.addItem("PP-OCR ONNX nội bộ (~20 MB, nhanh)", "embedded")
        self.ocr_combo.addItem(
            "Server ReadInvoice-Offline (127.0.0.1:8765)", "readinvoice_server"
        )
        self.ocr_combo.setCurrentIndex(
            0 if config.ocr_backend == "embedded" else 1
        )
        form.addRow("Nguồn OCR:", self.ocr_combo)

        self.translator_combo = QComboBox()
        self.translator_combo.addItem("Google Translate online (0 MB, nhanh)", "online")
        self.translator_combo.addItem(
            "Argos Translate offline (tùy chọn)", "argos_offline"
        )
        self.translator_combo.setCurrentIndex(
            0 if config.translator_backend == "online" else 1
        )
        form.addRow("Công cụ dịch:", self.translator_combo)

        self.server_url_edit = QLineEdit(config.readinvoice_server_url)
        form.addRow("URL ReadInvoice server:", self.server_url_edit)

        self.hotkey_quick_edit = QLineEdit(config.hotkey_quick_translate)
        form.addRow("Phím tắt dịch vùng đã lưu:", self.hotkey_quick_edit)

        self.hotkey_snip_edit = QLineEdit(config.hotkey_snip)
        form.addRow("Phím tắt chụp chọn vùng mới:", self.hotkey_snip_edit)

        self.hotkey_swap_edit = QLineEdit(config.hotkey_swap)
        form.addRow("Phím tắt đảo EN↔VI:", self.hotkey_swap_edit)

        self.upscale_spin = QSpinBox()
        self.upscale_spin.setRange(0, 4000)
        self.upscale_spin.setSingleStep(100)
        self.upscale_spin.setValue(config.upscale_min_width)
        form.addRow("Upscale ảnh nhỏ (0 = tắt, nhanh nhất):", self.upscale_spin)

        self.merge_para_chk = QCheckBox("Gộp dòng xuống hàng thành đoạn (dịch chuẩn ngữ cảnh)")
        self.merge_para_chk.setChecked(config.merge_paragraphs)
        form.addRow("", self.merge_para_chk)

        self.show_toolbar_chk = QCheckBox("Hiện thanh công cụ nổi khi mở app")
        self.show_toolbar_chk.setChecked(config.show_floating_toolbar)
        form.addRow("", self.show_toolbar_chk)

        self.keep_on_top_chk = QCheckBox("Luôn giữ cửa sổ kết quả trên cùng")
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
            direction=self.direction_combo.currentData(),
            display_mode=self.mode_combo.currentData(),
            ocr_backend=self.ocr_combo.currentData(),
            translator_backend=self.translator_combo.currentData(),
            readinvoice_server_url=self.server_url_edit.text().strip(),
            hotkey_quick_translate=self.hotkey_quick_edit.text().strip()
            or "<ctrl>+<shift>+d",
            hotkey_snip=self.hotkey_snip_edit.text().strip() or "<ctrl>+<shift>+q",
            hotkey_swap=self.hotkey_swap_edit.text().strip() or "<ctrl>+<shift>+s",
            upscale_min_width=self.upscale_spin.value(),
            merge_paragraphs=self.merge_para_chk.isChecked(),
            show_floating_toolbar=self.show_toolbar_chk.isChecked(),
            keep_on_top=self.keep_on_top_chk.isChecked(),
        ).normalized()
