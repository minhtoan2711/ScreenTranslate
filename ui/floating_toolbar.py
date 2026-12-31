"""Compact dark-mode floating pill toolbar for Game Translation mode."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from app.config import AppConfig


class FloatingToolbar(QWidget):
    """Always-on-top mini pill: Vùng | Dịch ngay | Viền | EN↔VI | Cài đặt | Ẩn."""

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
                background-color: rgba(24, 24, 28, 240);
                border: 1px solid #353540;
                border-radius: 18px;
            }
            QLabel#statusLbl {
                color: #a1a1aa;
                font-size: 11px;
                padding: 0 5px;
            }
            QPushButton {
                background: transparent;
                color: #e4e4e7;
                border: none;
                border-radius: 12px;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #2c2c35;
                color: #ffffff;
            }
            QPushButton:checked {
                background-color: #1e3a5f;
                color: #93c5fd;
            }
            QPushButton:disabled {
                color: #52525b;
            }
            QPushButton#primaryBtn {
                background-color: #1d4ed8;
                color: #ffffff;
            }
            QPushButton#primaryBtn:hover {
                background-color: #2563eb;
            }
            QPushButton#primaryBtn:disabled {
                background-color: #27272f;
                color: #52525b;
            }
            """
        )

        row = QHBoxLayout(container)
        row.setContentsMargins(10, 5, 8, 5)
        row.setSpacing(4)

        self.grip_label = QLabel("⋮⋮")
        self.grip_label.setStyleSheet("color: #71717a; font-size: 13px; padding: 0 2px;")
        row.addWidget(self.grip_label)

        self.btn_select = QPushButton("⌖ Vùng")
        self.btn_select.setToolTip("Kéo chọn và lưu vùng dịch cố định (hộp thoại game)")
        self.btn_select.clicked.connect(self.request_select_region.emit)
        row.addWidget(self.btn_select)

        self.btn_translate = QPushButton("▶ Dịch")
        self.btn_translate.setObjectName("primaryBtn")
        self.btn_translate.clicked.connect(self.request_quick_translate.emit)
        row.addWidget(self.btn_translate)

        self.btn_frame = QPushButton("▢ Viền")
        self.btn_frame.setCheckable(True)
        self.btn_frame.setToolTip("Hiện/ẩn viền nét đứt đánh dấu vùng dịch đã lưu")
        self.btn_frame.clicked.connect(self.request_toggle_frame.emit)
        row.addWidget(self.btn_frame)

        self.btn_dir = QPushButton(config.direction_label())
        self.btn_dir.clicked.connect(self.request_swap.emit)
        row.addWidget(self.btn_dir)

        self.status_label = QLabel("—")
        self.status_label.setObjectName("statusLbl")
        row.addWidget(self.status_label)

        self.btn_settings = QPushButton("⚙")
        self.btn_settings.setToolTip("Cài đặt")
        self.btn_settings.setFixedWidth(28)
        self.btn_settings.clicked.connect(self.request_settings.emit)
        row.addWidget(self.btn_settings)

        self.btn_hide = QPushButton("✕")
        self.btn_hide.setToolTip("Ẩn xuống khay hệ thống")
        self.btn_hide.setFixedWidth(28)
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
            f"Dịch ngay vùng đã lưu ({config.hotkey_quick_translate})"
        )
        if has_region:
            _, _, w, h = config.saved_region_tuple()  # type: ignore[misc]
            self.status_label.setText(f"{w}×{h}")
        else:
            self.status_label.setText("Chưa chọn")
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
