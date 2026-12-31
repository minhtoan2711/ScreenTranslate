"""System tray icon and menu for ScreenTranslate."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from app.config import AppConfig


def _build_default_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#0ea5e9"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Sans Serif", 24, QFont.Weight.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "ST")
    painter.end()
    return QIcon(pixmap)


class ScreenTranslateTray(QSystemTrayIcon):
    """System tray controller exposing capture, game mode, clipboard, and settings."""

    action_toggle_toolbar = pyqtSignal()
    action_select_region = pyqtSignal()
    action_quick_translate = pyqtSignal()
    action_snip = pyqtSignal()
    action_paste = pyqtSignal()
    action_open_file = pyqtSignal()
    action_swap = pyqtSignal()
    action_toggle_mode = pyqtSignal()
    action_settings = pyqtSignal()
    action_quit = pyqtSignal()

    def __init__(self, config: AppConfig) -> None:
        super().__init__(_build_default_icon())
        self.setToolTip("ScreenTranslate (Offline EN ↔ VI)")

        self._menu = QMenu()
        self._act_toolbar = QAction("Hiện/Ẩn thanh công cụ nổi", self._menu)
        self._act_toolbar.triggered.connect(self.action_toggle_toolbar.emit)

        self._act_select_region = QAction("Chọn vùng dịch game cố định", self._menu)
        self._act_select_region.triggered.connect(self.action_select_region.emit)

        self._act_quick = QAction("", self._menu)
        self._act_quick.triggered.connect(self.action_quick_translate.emit)

        self._act_snip = QAction("", self._menu)
        self._act_snip.triggered.connect(self.action_snip.emit)

        self._act_paste = QAction("Dịch ảnh từ Clipboard", self._menu)
        self._act_paste.triggered.connect(self.action_paste.emit)

        self._act_file = QAction("Mở file ảnh để dịch...", self._menu)
        self._act_file.triggered.connect(self.action_open_file.emit)

        self._act_swap = QAction("", self._menu)
        self._act_swap.triggered.connect(self.action_swap.emit)

        self._act_mode = QAction("", self._menu)
        self._act_mode.triggered.connect(self.action_toggle_mode.emit)

        self._act_settings = QAction("Cài đặt...", self._menu)
        self._act_settings.triggered.connect(self.action_settings.emit)

        self._act_quit = QAction("Thoát", self._menu)
        self._act_quit.triggered.connect(self.action_quit.emit)

        self._menu.addAction(self._act_toolbar)
        self._menu.addSeparator()
        self._menu.addAction(self._act_select_region)
        self._menu.addAction(self._act_quick)
        self._menu.addAction(self._act_snip)
        self._menu.addSeparator()
        self._menu.addAction(self._act_paste)
        self._menu.addAction(self._act_file)
        self._menu.addSeparator()
        self._menu.addAction(self._act_swap)
        self._menu.addAction(self._act_mode)
        self._menu.addSeparator()
        self._menu.addAction(self._act_settings)
        self._menu.addAction(self._act_quit)

        self.setContextMenu(self._menu)
        self.refresh_config(config)

    def refresh_config(self, config: AppConfig) -> None:
        self._act_quick.setText(
            f"Dịch nhanh vùng đã lưu ({config.hotkey_quick_translate})"
        )
        self._act_quick.setEnabled(config.saved_region_tuple() is not None)
        self._act_snip.setText(f"Chụp chọn vùng mới ({config.hotkey_snip})")
        self._act_swap.setText(
            f"Hướng: {config.direction_label()} — nhấn để đảo ({config.hotkey_swap})"
        )
        mode_text = (
            "Hiển thị: Overlay (chuyển sang Popup)"
            if config.display_mode == "overlay"
            else "Hiển thị: Popup (chuyển sang Overlay)"
        )
        self._act_mode.setText(mode_text)

    def notify(self, title: str, message: str) -> None:
        if self.supportsMessages():
            self.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 3000)
