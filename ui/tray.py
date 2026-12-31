"""Minimal 4-item system tray menu for ScreenTranslate."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon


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
    """Ultra-clean tray menu: Fixed Region | Quick Translate | Settings | Quit."""

    action_fixed = pyqtSignal()
    action_quick = pyqtSignal()
    action_settings = pyqtSignal()
    action_quit = pyqtSignal()

    def __init__(self) -> None:
        super().__init__(_build_default_icon())
        self.setToolTip("ScreenTranslate (EN → VI)")

        self._menu = QMenu()
        self._act_fixed = QAction("Dịch theo vùng cố định (Alt+Shift+D)", self._menu)
        self._act_fixed.triggered.connect(self.action_fixed.emit)

        self._act_quick = QAction("Dịch nhanh (Alt+Shift+Q)", self._menu)
        self._act_quick.triggered.connect(self.action_quick.emit)

        self._act_settings = QAction("Cài đặt...", self._menu)
        self._act_settings.triggered.connect(self.action_settings.emit)

        self._act_quit = QAction("Thoát", self._menu)
        self._act_quit.triggered.connect(self.action_quit.emit)

        self._menu.addAction(self._act_fixed)
        self._menu.addAction(self._act_quick)
        self._menu.addSeparator()
        self._menu.addAction(self._act_settings)
        self._menu.addAction(self._act_quit)

        self.setContextMenu(self._menu)

    def refresh_hotkeys(self, hotkey_fixed: str, hotkey_quick: str) -> None:
        from ui.settings_dialog import format_hotkey_display

        self._act_fixed.setText(
            f"Dịch theo vùng cố định ({format_hotkey_display(hotkey_fixed)})"
        )
        self._act_quick.setText(f"Dịch nhanh ({format_hotkey_display(hotkey_quick)})")

    def notify(self, title: str, message: str) -> None:
        if self.supportsMessages():
            self.showMessage(
                title, message, QSystemTrayIcon.MessageIcon.Information, 2500
            )
