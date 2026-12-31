"""Entrypoint for the ScreenTranslate desktop app."""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from app.controller import AppController


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("ScreenTranslate")
    app.setQuitOnLastWindowClosed(False)

    controller = AppController(app)
    controller.tray.notify(
        "ScreenTranslate đã sẵn sàng",
        f"Chọn vùng cố định trên thanh công cụ, rồi nhấn {controller.config.hotkey_quick_translate} để dịch nhanh ({controller.config.direction_label()}).",
    )
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
