"""Entrypoint for the ScreenTranslate Windows desktop app (EN -> VI)."""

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
        "ScreenTranslate sẵn sàng (EN → VI)",
        "Ctrl+Shift+D: Dịch theo vùng cố định · Ctrl+Shift+Q: Dịch nhanh",
    )
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
