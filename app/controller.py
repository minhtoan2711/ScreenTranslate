"""Main application controller wiring hotkeys, tray, capture, OCR, and UI."""

from __future__ import annotations

from typing import Optional, Tuple

from PIL import Image
from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app.capture import capture_region
from app.config import AppConfig, load_config, save_config
from app.hotkey import GlobalHotkeyManager
from app.workers import OcrTranslateWorker, PipelineResult
from ocr.engine import EmbeddedOcrEngine
from translator.argos_engine import ArgosTranslator
from ui.result_overlay import ResultOverlayWindow
from ui.result_popup import ResultPopupWindow
from ui.settings_dialog import SettingsDialog
from ui.snip_overlay import SnipOverlay
from ui.tray import ScreenTranslateTray


def _qimage_to_pil(qimg: QImage) -> Image.Image:
    converted = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    width = converted.width()
    height = converted.height()
    ptr = converted.bits()
    ptr.setsize(converted.sizeInBytes())
    return Image.frombytes("RGBA", (width, height), ptr.asstring()).convert("RGB")


class AppController(QObject):
    """Coordinates the ScreenTranslate desktop lifecycle."""

    _sig_snip = pyqtSignal()
    _sig_swap = pyqtSignal()

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config: AppConfig = load_config()
        self.ocr_engine = EmbeddedOcrEngine(
            upscale_min_width=self.config.upscale_min_width
        )
        self.translator = ArgosTranslator(cache_size=self.config.cache_size)

        self._active_worker: Optional[OcrTranslateWorker] = None
        self._last_result: Optional[PipelineResult] = None
        self._last_image: Optional[Image.Image] = None
        self._last_rect: Optional[Tuple[int, int, int, int]] = None

        self.snip_overlay = SnipOverlay()
        self.snip_overlay.region_selected.connect(self._on_region_selected)

        self.result_overlay = ResultOverlayWindow(keep_on_top=self.config.keep_on_top)
        self.result_overlay.request_popup.connect(self._show_popup_from_last)
        self.result_overlay.request_swap.connect(self._swap_and_rerun)
        self.result_overlay.request_resnip.connect(self.start_snip)

        self.result_popup = ResultPopupWindow(
            translator=self.translator, keep_on_top=self.config.keep_on_top
        )
        self.result_popup.request_overlay.connect(self._show_overlay_from_last)
        self.result_popup.request_swap.connect(self._swap_and_rerun)
        self.result_popup.request_resnip.connect(self.start_snip)

        self.tray = ScreenTranslateTray(self.config)
        self.tray.action_snip.connect(self.start_snip)
        self.tray.action_paste.connect(self.translate_from_clipboard)
        self.tray.action_open_file.connect(self.translate_from_file)
        self.tray.action_swap.connect(self.swap_direction)
        self.tray.action_toggle_mode.connect(self.toggle_display_mode)
        self.tray.action_settings.connect(self.open_settings)
        self.tray.action_quit.connect(self.shutdown)
        self.tray.show()

        self._sig_snip.connect(self.start_snip, Qt.ConnectionType.QueuedConnection)
        self._sig_swap.connect(self.swap_direction, Qt.ConnectionType.QueuedConnection)

        self.hotkeys = GlobalHotkeyManager(
            hotkey_snip=self.config.hotkey_snip,
            hotkey_swap=self.config.hotkey_swap,
            on_snip=self._sig_snip.emit,
            on_swap=self._sig_swap.emit,
        )
        try:
            self.hotkeys.start()
        except Exception as exc:
            self.tray.notify("Không đăng ký được phím tắt toàn cục", str(exc))

    def start_snip(self) -> None:
        if self.snip_overlay.isVisible():
            return
        self.snip_overlay.begin(self.config.direction_label())

    def swap_direction(self) -> None:
        self.config.swap_direction()
        save_config(self.config)
        self.tray.refresh_config(self.config)
        self.tray.notify(
            "ScreenTranslate", f"Đã chuyển hướng dịch: {self.config.direction_label()}"
        )

    def toggle_display_mode(self) -> None:
        self.config.display_mode = (
            "popup" if self.config.display_mode == "overlay" else "overlay"
        )
        save_config(self.config)
        self.tray.refresh_config(self.config)
        self.tray.notify(
            "ScreenTranslate",
            f"Chế độ hiển thị: {'Popup song song' if self.config.display_mode == 'popup' else 'Overlay trên ảnh'}",
        )

    def translate_from_clipboard(self) -> None:
        clipboard = self.app.clipboard()
        qimg = clipboard.image()
        if qimg.isNull():
            self.tray.notify("Clipboard trống", "Chưa có ảnh trong clipboard.")
            return
        self._process_image(_qimage_to_pil(qimg), screen_rect=None)

    def translate_from_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            None,
            "Chọn ảnh chụp màn hình",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        if not path:
            return
        try:
            img = Image.open(path).convert("RGB")
        except Exception as exc:
            QMessageBox.warning(None, "Lỗi mở ảnh", str(exc))
            return
        self._process_image(img, screen_rect=None)

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.config)
        if dlg.exec():
            new_cfg = dlg.to_config()
            hotkeys_changed = (
                new_cfg.hotkey_snip != self.config.hotkey_snip
                or new_cfg.hotkey_swap != self.config.hotkey_swap
            )
            self.config = new_cfg
            self.ocr_engine.upscale_min_width = self.config.upscale_min_width
            save_config(self.config)
            self.tray.refresh_config(self.config)
            self.result_overlay.set_keep_on_top(self.config.keep_on_top)
            self.result_popup.set_keep_on_top(self.config.keep_on_top)
            if hotkeys_changed:
                try:
                    self.hotkeys.update(
                        self.config.hotkey_snip, self.config.hotkey_swap
                    )
                except Exception as exc:
                    self.tray.notify("Lỗi cập nhật phím tắt", str(exc))

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        try:
            img = capture_region(left, top, width, height)
        except Exception as exc:
            self.tray.notify("Lỗi chụp màn hình", str(exc))
            return
        self._process_image(img, screen_rect=(left, top, width, height))

    def _process_image(
        self, image: Image.Image, screen_rect: Optional[Tuple[int, int, int, int]]
    ) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            self.tray.notify("Đang xử lý", "Vui lòng chờ lượt dịch hiện tại xong.")
            return

        self._last_image = image
        self._last_rect = screen_rect

        worker = OcrTranslateWorker(
            image=image,
            direction=self.config.direction,
            ocr_backend=self.config.ocr_backend,
            readinvoice_server_url=self.config.readinvoice_server_url,
            embedded_engine=self.ocr_engine,
            translator=self.translator,
            screen_rect=screen_rect,
            parent=self,
        )
        worker.status.connect(lambda msg: self.tray.notify("ScreenTranslate", msg))
        worker.finished_ok.connect(self._on_pipeline_done)
        worker.failed.connect(self._on_pipeline_error)
        self._active_worker = worker
        worker.start()

    def _on_pipeline_done(self, result: PipelineResult) -> None:
        self._last_result = result
        if not result.lines:
            self.tray.notify("Không thấy chữ", "Không phát hiện văn bản trong vùng chọn.")
            return

        if self.config.display_mode == "overlay" and result.has_bboxes:
            self.result_popup.hide()
            self.result_overlay.display_result(result)
        else:
            self.result_overlay.hide()
            self.result_popup.display_result(result)

    def _on_pipeline_error(self, message: str) -> None:
        self.tray.notify("Lỗi OCR / Dịch", message)
        QMessageBox.warning(None, "ScreenTranslate — Lỗi", message)

    def _show_popup_from_last(self) -> None:
        if self._last_result is not None:
            self.result_overlay.hide()
            self.result_popup.display_result(self._last_result)

    def _show_overlay_from_last(self) -> None:
        if self._last_result is not None and self._last_result.has_bboxes:
            self.result_popup.hide()
            self.result_overlay.display_result(self._last_result)
        else:
            self.tray.notify(
                "Không có tọa độ dòng",
                "Server ReadInvoice không trả bbox nên chỉ xem được ở chế độ Popup.",
            )

    def _swap_and_rerun(self) -> None:
        self.swap_direction()
        if self._last_image is not None:
            self._process_image(self._last_image, self._last_rect)

    def shutdown(self) -> None:
        self.hotkeys.stop()
        self.tray.hide()
        self.app.quit()
