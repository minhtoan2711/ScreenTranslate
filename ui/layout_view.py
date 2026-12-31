"""Reusable scrollable 1-column / 2-column dark-mode text renderer."""

from __future__ import annotations

from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class TranslationContentView(QScrollArea):
    """Scrollable view that renders either plain text or a clean 2-column table."""

    def __init__(
        self,
        text_color: str = "#fafafa",
        font_size: int = 14,
        bold: bool = True,
        max_height: int = 280,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._text_color = text_color
        self._font_size = font_size
        self._bold = bold
        self._max_height = max_height

        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(
            """
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #3f3f4a;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
            """
        )

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._outer = QVBoxLayout(self._container)
        self._outer.setContentsMargins(0, 0, 2, 0)
        self._outer.setSpacing(6)
        self.setWidget(self._container)

    def _clear(self) -> None:
        while self._outer.count():
            item = self._outer.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        weight = "700" if self._bold else "400"
        lbl.setStyleSheet(
            f"color: {self._text_color}; font-size: {self._font_size}px; "
            f"font-weight: {weight}; background: transparent;"
        )
        return lbl

    def set_plain_text(self, text: str) -> None:
        self._clear()
        if text:
            self._outer.addWidget(self._make_label(text))
        self._fit_height()

    def set_rows(self, columns: int, rows: List[List[str]], fallback_text: str = "") -> None:
        self._clear()
        if columns >= 2 and rows:
            table = QFrame()
            table.setStyleSheet(
                "QFrame#tbl { background-color: #16161a; border: 1px solid #2e2e38; border-radius: 8px; }"
            )
            table.setObjectName("tbl")
            grid = QGridLayout(table)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(0)

            for r_idx, row in enumerate(rows):
                for c_idx in range(2):
                    cell_text = row[c_idx] if c_idx < len(row) else ""
                    cell = QFrame()
                    border_top = "border-top: 1px solid #2a2a33;" if r_idx > 0 else ""
                    border_left = "border-left: 1px solid #2a2a33;" if c_idx > 0 else ""
                    cell.setStyleSheet(
                        f"QFrame {{ background: transparent; {border_top} {border_left} }}"
                    )
                    cl = QVBoxLayout(cell)
                    cl.setContentsMargins(9, 6, 9, 6)
                    cl.addWidget(self._make_label(cell_text))
                    grid.addWidget(cell, r_idx, c_idx)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            self._outer.addWidget(table)
        else:
            if fallback_text:
                self._outer.addWidget(self._make_label(fallback_text))
        self._fit_height()

    def _fit_height(self) -> None:
        self._container.adjustSize()
        self._outer.activate()
        width = max(360, self.viewport().width())
        hint_h = self._container.heightForWidth(width)
        if hint_h <= 0:
            hint_h = self._container.sizeHint().height()
        target_h = min(self._max_height, max(24, hint_h + 6))
        self.setMinimumHeight(target_h)
        self.setMaximumHeight(self._max_height)
        self.updateGeometry()
