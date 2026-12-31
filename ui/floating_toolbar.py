"""Compact draggable floating toolbar for Game Translation mode."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from app.config import AppConfig


class FloatingToolbar(QWidget):
    """Always-on-top mini bar: Set Region | Translate Now | Frame | EN↔VI | Settings | Hide."""

    request_select_region = pyqtSignal()
    request_quick_translate = pyqtSignal()
    request_toggle_frame = pyqtSignal()
    request_swap = pyqtSignal()
    request_settings = pyqtSignal()
    request_hide = pyqtSignal()

    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self._drag_offset: QPoint | None = None
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        container = QWidget(self)
        container.setObjectName("toolbarPill")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(container)

        self.setStyleSheet(
            """
            QWidget#toolbarPill {
                background-color: rgba(15, 23, 42, 235);
                border: 1px solid #334155;
                border-radius: 10px;
            }
            QLabel#statusLbl {
                color: #94a3b8;
                font-size: 11px;
                padding: 0 6px;
            }
            QPushButton {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #334155;
            }
            QPushButton:disabled {
                color: #64748b;
                background-color: #0f172a;
                border-color: #1e293b;
            }
            QPushButton#primaryBtn {
                background-color: #0284c7;
                border-color: #38bdf8;
            }
            QPushButton#primaryBtn:hover {
                background-color: #0369a1;
            }
            QPushButton#primaryBtn:disabled {
                background-color: #1e293b;
                border-color: #334155;
                color: #64748b;
            }
            """
        )

        row = QHBoxLayout(container)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(6)

        self.grip_label = QLabel("⋮⋮ ST")
        self.grip_label.setStyleSheet(
            "color: #38bdf8; font-weight: 700; font-size: 12px; padding-right: 2px;"
        )
        row.addWidget(self.grip_label)

        self.btn_select = QPushButton("Chọn vùng")
        self.btn_select.setToolTip("Kéo chọn và lưu vùng dịch cố định (ví dụ hộp thoại game)")
        self.btn_select.clicked.connect(self.request_select_region.emit)
        row.addWidget(self.btn_select)

        self.btn_translate = QPushButton("Dịch ngay")
        self.btn_translate.setObjectName("primaryBtn")
        self.btn_translate.clicked.connect(self.request_quick_translate.emit)
        row.addWidget(self.btn_translate)

        self.btn_frame = QPushButton("Khung")
        self.btn_frame.setCheckable(True)
        self.btn_frame.setToolTip("Hiện/ẩn khung nét đứt đánh dấu vùng dịch đã lưu")
        self.btn_frame.clicked.connect(self.request_toggle_frame.emit)
        row.addWidget(self.btn_frame)

        self.btn_dir = QPushButton(config.direction_label())
        self.btn_dir.clicked.connect(self.request_swap.emit)
        row.addWidget(self.btn_dir)

        self.status_label = QLabel("Chưa chọn vùng")
        self.status_label.setObjectName("statusLbl")
        row.addWidget(self.status_label)

        self.btn_settings = QPushButton("⚙")
        self.btn_settings.setToolTip("Cài đặt")
        self.btn_settings.setFixedWidth(30)
        self.btn_settings.clicked.connect(self.request_settings.emit)
        row.addWidget(self.btn_settings)

        self.btn_hide = QPushButton("✕")
        self.btn_hide.setToolTip("Ẩn thanh công cụ xuống khay hệ thống")
        self.btn_hide.setFixedWidth(30)
        self.btn_hide.clicked.connect(self.request_hide.emit)
        row.addWidget(self.btn_hide)

        self.refresh_config(config)
        self.adjustSize()
        self.move(40, 40)

    def refresh_config(self, config: AppConfig) -> None:
        self.btn_dir.setText(config.direction_label())
        has_region = config.saved_region_tuple() is not None
        self.btn_translate.setEnabled(has_region)
        self.btn_frame.setEnabled(has_region)
        self.btn_translate.setToolTip(
            f"Dịch lại vùng đã lưu ({config.hotkey_quick_translate})"
        )
        if has_region:
            _, _, w, h = config.saved_region_tuple()  # type: ignore[misc]
            self.status_label.setText(f"{w}×{h}")
        else:
            self.status_label.setText("Chưa chọn vùng")
        self.adjustSize()

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)
        self.adjustSize()

    def set_frame_checked(self, checked: bool) -> None:
        self.btn_frame.setChecked(checked)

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
