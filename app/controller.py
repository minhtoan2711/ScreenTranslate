"""Main application controller wiring hotkeys, floating toolbar, tray, capture, OCR, and UI."""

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
from translator.base import TranslatorBase
from translator.online_engine import OnlineTranslator
from ui.floating_toolbar import FloatingToolbar
from ui.region_frame import RegionFrameOverlay
from ui.result_overlay import ResultOverlayWindow
from ui.result_popup import ResultPopupWindow
from ui.settings_dialog import SettingsDialog
from ui.snip_overlay import SnipOverlay
from ui.tray import ScreenTranslateTray


def _build_translator(cfg: AppConfig) -> TranslatorBase:
    if cfg.translator_backend == "argos_offline":
        return ArgosTranslator(cache_size=cfg.cache_size)
    return OnlineTranslator(cache_size=cfg.cache_size)


def _qimage_to_pil(qimg: QImage) -> Image.Image:
    converted = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    width = converted.width()
    height = converted.height()
    ptr = converted.bits()
    ptr.setsize(converted.sizeInBytes())
    return Image.frombytes("RGBA", (width, height), ptr.asstring()).convert("RGB")


class AppController(QObject):
    """Coordinates the ScreenTranslate desktop lifecycle and Game Translation mode."""

    _sig_snip = pyqtSignal()
    _sig_quick = pyqtSignal()
    _sig_swap = pyqtSignal()

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config: AppConfig = load_config()
        self.ocr_engine = EmbeddedOcrEngine(
            upscale_min_width=self.config.upscale_min_width
        )
        self.translator: TranslatorBase = _build_translator(self.config)

        self._active_worker: Optional[OcrTranslateWorker] = None
        self._last_result: Optional[PipelineResult] = None
        self._last_image: Optional[Image.Image] = None
        self._last_rect: Optional[Tuple[int, int, int, int]] = None
        self._snip_saves_region = False
        self._frame_enabled = False

        self.snip_overlay = SnipOverlay()
        self.snip_overlay.region_selected.connect(self._on_region_selected)

        self.region_frame = RegionFrameOverlay()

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

        self.toolbar = FloatingToolbar(self.config)
        self.toolbar.request_select_region.connect(self.start_select_fixed_region)
        self.toolbar.request_quick_translate.connect(self.quick_translate_saved_region)
        self.toolbar.request_toggle_frame.connect(self.toggle_region_frame)
        self.toolbar.request_swap.connect(self.swap_direction)
        self.toolbar.request_settings.connect(self.open_settings)
        self.toolbar.request_hide.connect(self.toolbar.hide)
        if self.config.show_floating_toolbar:
            self.toolbar.show()

        self.tray = ScreenTranslateTray(self.config)
        self.tray.action_toggle_toolbar.connect(self.toggle_toolbar)
        self.tray.action_select_region.connect(self.start_select_fixed_region)
        self.tray.action_quick_translate.connect(self.quick_translate_saved_region)
        self.tray.action_snip.connect(self.start_snip)
        self.tray.action_paste.connect(self.translate_from_clipboard)
        self.tray.action_open_file.connect(self.translate_from_file)
        self.tray.action_swap.connect(self.swap_direction)
        self.tray.action_toggle_mode.connect(self.toggle_display_mode)
        self.tray.action_settings.connect(self.open_settings)
        self.tray.action_quit.connect(self.shutdown)
        self.tray.show()

        self._sig_snip.connect(self.start_snip, Qt.ConnectionType.QueuedConnection)
        self._sig_quick.connect(
            self.quick_translate_saved_region, Qt.ConnectionType.QueuedConnection
        )
        self._sig_swap.connect(self.swap_direction, Qt.ConnectionType.QueuedConnection)

        self.hotkeys = GlobalHotkeyManager(
            hotkey_snip=self.config.hotkey_snip,
            hotkey_quick_translate=self.config.hotkey_quick_translate,
            hotkey_swap=self.config.hotkey_swap,
            on_snip=self._sig_snip.emit,
            on_quick_translate=self._sig_quick.emit,
            on_swap=self._sig_swap.emit,
        )
        try:
            self.hotkeys.start()
        except Exception as exc:
            self.tray.notify("Không đăng ký được phím tắt toàn cục", str(exc))

    def _refresh_ui_config(self) -> None:
        self.tray.refresh_config(self.config)
        self.toolbar.refresh_config(self.config)

    def toggle_toolbar(self) -> None:
        if self.toolbar.isVisible():
            self.toolbar.hide()
        else:
            self.toolbar.show()
            self.toolbar.raise_()

    def toggle_region_frame(self) -> None:
        region = self.config.saved_region_tuple()
        if region is None:
            self._frame_enabled = False
            self.toolbar.set_frame_checked(False)
            self.tray.notify("Chưa có vùng dịch", "Hãy bấm 'Chọn vùng' trước.")
            return

        self._frame_enabled = not self._frame_enabled
        self.toolbar.set_frame_checked(self._frame_enabled)
        if self._frame_enabled:
            self.region_frame.show_region(*region)
        else:
            self.region_frame.hide()

    def start_select_fixed_region(self) -> None:
        """Select and save a fixed screen region (e.g. game dialogue box)."""
        if self.snip_overlay.isVisible():
            return
        self._snip_saves_region = True
        self.region_frame.hide()
        self.snip_overlay.begin(
            self.config.direction_label(),
            hint=(
                f"Kéo chọn VÙNG DỊCH CỐ ĐỊNH (bấm {self.config.hotkey_quick_translate} để dịch lại) • Esc để hủy"
            ),
        )

    def start_snip(self) -> None:
        """Ad-hoc one-off screen snip & translate."""
        if self.snip_overlay.isVisible():
            return
        self._snip_saves_region = False
        self.snip_overlay.begin(self.config.direction_label())

    def quick_translate_saved_region(self) -> None:
        """Capture and translate the saved region immediately without re-selecting."""
        region = self.config.saved_region_tuple()
        if region is None:
            self.tray.notify(
                "Chưa lưu vùng dịch game",
                "Đang mở chế độ chọn vùng cố định...",
            )
            self.start_select_fixed_region()
            return

        was_frame_visible = self.region_frame.isVisible()
        if was_frame_visible:
            self.region_frame.hide()
            self.app.processEvents()

        try:
            img = capture_region(*region)
        except Exception as exc:
            if was_frame_visible and self._frame_enabled:
                self.region_frame.show_region(*region)
            self.tray.notify("Lỗi chụp vùng đã lưu", str(exc))
            return

        if was_frame_visible and self._frame_enabled:
            self.region_frame.show_region(*region)
        self._process_image(img, screen_rect=region)

    def swap_direction(self) -> None:
        self.config.swap_direction()
        save_config(self.config)
        self._refresh_ui_config()
        self.tray.notify(
            "ScreenTranslate", f"Đã chuyển hướng dịch: {self.config.direction_label()}"
        )

    def toggle_display_mode(self) -> None:
        self.config.display_mode = (
            "popup" if self.config.display_mode == "overlay" else "overlay"
        )
        save_config(self.config)
        self._refresh_ui_config()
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
                or new_cfg.hotkey_quick_translate
                != self.config.hotkey_quick_translate
                or new_cfg.hotkey_swap != self.config.hotkey_swap
            )
            translator_changed = (
                new_cfg.translator_backend != self.config.translator_backend
            )
            self.config = new_cfg
            self.ocr_engine.upscale_min_width = self.config.upscale_min_width
            if translator_changed:
                self.translator = _build_translator(self.config)
                self.result_popup.translator = self.translator
            save_config(self.config)
            self._refresh_ui_config()
            self.result_overlay.set_keep_on_top(self.config.keep_on_top)
            self.result_popup.set_keep_on_top(self.config.keep_on_top)
            if hotkeys_changed:
                try:
                    self.hotkeys.update(
                        self.config.hotkey_snip,
                        self.config.hotkey_quick_translate,
                        self.config.hotkey_swap,
                    )
                except Exception as exc:
                    self.tray.notify("Lỗi cập nhật phím tắt", str(exc))

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        if self._snip_saves_region:
            self.config.saved_region = [left, top, width, height]
            save_config(self.config)
            self._refresh_ui_config()
            if self._frame_enabled:
                self.region_frame.show_region(left, top, width, height)
            self.tray.notify(
                "Đã lưu vùng dịch game",
                f"Kích thước {width}×{height} px. Bấm {self.config.hotkey_quick_translate} để dịch nhanh!",
            )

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
        self.toolbar.set_status("Đang dịch...")

        worker = OcrTranslateWorker(
            image=image,
            direction=self.config.direction,
            ocr_backend=self.config.ocr_backend,
            readinvoice_server_url=self.config.readinvoice_server_url,
            embedded_engine=self.ocr_engine,
            translator=self.translator,
            screen_rect=screen_rect,
            merge_paragraphs=self.config.merge_paragraphs,
            display_mode=self.config.display_mode,
            parent=self,
        )
        worker.status.connect(lambda msg: self.toolbar.set_status(msg))
        worker.finished_ok.connect(self._on_pipeline_done)
        worker.failed.connect(self._on_pipeline_error)
        self._active_worker = worker
        worker.start()

    def _on_pipeline_done(self, result: PipelineResult) -> None:
        self._last_result = result
        if not result.lines:
            self.toolbar.set_status("Không thấy chữ")
            self.tray.notify("Không thấy chữ", "Không phát hiện văn bản trong vùng chọn.")
            return
        self.toolbar.set_status(f"Xong · {result.elapsed_sec}s")

        if self.config.display_mode == "overlay" and result.has_bboxes:
            self.result_popup.hide()
            self.result_overlay.display_result(result)
        else:
            self.result_overlay.hide()
            self.result_popup.display_result(result)

    def _on_pipeline_error(self, message: str) -> None:
        self.toolbar.set_status("Lỗi")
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
        self.region_frame.hide()
        self.toolbar.hide()
        self.tray.hide()
        self.app.quit()
