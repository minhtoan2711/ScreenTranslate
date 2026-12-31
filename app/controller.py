"""Streamlined application controller for ScreenTranslate (Windows EN -> VI)."""

from __future__ import annotations

from typing import Optional, Tuple

from PIL import Image
from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMessageBox

from app.capture import capture_region
from app.config import AppConfig, load_config, save_config
from app.hotkey import GlobalHotkeyManager
from app.workers import OcrTranslateWorker, PipelineResult, image_signature
from ocr.engine import EmbeddedOcrEngine
from translator.base import TranslatorBase
from translator.edge_engine import EdgeTranslator
from translator.online_engine import OnlineTranslator
from ui.floating_toolbar import FloatingToolbar
from ui.region_frame import RegionFrameOverlay
from ui.result_popup import ResultPopupWindow
from ui.settings_dialog import SettingsDialog
from ui.snip_overlay import SnipOverlay
from ui.tray import ScreenTranslateTray


def _build_translator(cfg: AppConfig) -> TranslatorBase:
    if cfg.translator_backend == "google":
        return OnlineTranslator(cache_size=cfg.cache_size)
    return EdgeTranslator(cache_size=cfg.cache_size)


class AppController(QObject):
    """Coordinates Fixed-Region translation (Ctrl+Shift+D/S) and Quick Translate (Q)."""

    _sig_fixed = pyqtSignal()
    _sig_reselect = pyqtSignal()
    _sig_quick = pyqtSignal()

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config: AppConfig = load_config()
        self.ocr_engine = EmbeddedOcrEngine(
            upscale_min_width=self.config.upscale_min_width,
            backend=self.config.ocr_backend,
        )
        self.ocr_engine.warmup()
        self.translator: TranslatorBase = _build_translator(self.config)

        self._active_worker: Optional[OcrTranslateWorker] = None
        self._snip_mode: str = "quick"  # "fixed" | "quick"
        self._frame_enabled: bool = False
        self._last_fixed_hash: str = ""
        self._last_fixed_result: Optional[PipelineResult] = None

        self.snip_overlay = SnipOverlay()
        self.snip_overlay.region_selected.connect(self._on_region_selected)

        self.region_frame = RegionFrameOverlay()

        self.toolbar = FloatingToolbar(show_original=self.config.show_original_text)
        self.toolbar.request_reselect.connect(self.start_reselect_fixed_region)
        self.toolbar.request_translate.connect(self.translate_fixed_region)
        self.toolbar.request_toggle_original.connect(self._on_toggle_original)
        self.toolbar.request_toggle_frame.connect(self.toggle_region_frame)
        self.toolbar.request_close_all.connect(self.close_fixed_session)
        self.toolbar.set_has_region(self.config.saved_region_tuple() is not None)

        self.quick_popup = ResultPopupWindow(keep_on_top=self.config.keep_on_top)
        self.quick_popup.request_resnip.connect(self.start_quick_translate)

        self.tray = ScreenTranslateTray()
        self.tray.refresh_hotkeys(self.config.hotkey_fixed, self.config.hotkey_quick)
        self.tray.action_fixed.connect(self.trigger_fixed_mode)
        self.tray.action_quick.connect(self.start_quick_translate)
        self.tray.action_settings.connect(self.open_settings)
        self.tray.action_quit.connect(self.shutdown)
        self.tray.show()

        self._sig_fixed.connect(
            self.trigger_fixed_mode, Qt.ConnectionType.QueuedConnection
        )
        self._sig_reselect.connect(
            self.start_reselect_fixed_region, Qt.ConnectionType.QueuedConnection
        )
        self._sig_quick.connect(
            self.start_quick_translate, Qt.ConnectionType.QueuedConnection
        )

        self.hotkeys = GlobalHotkeyManager(
            hotkey_fixed=self.config.hotkey_fixed,
            hotkey_reselect=self.config.hotkey_reselect,
            hotkey_quick=self.config.hotkey_quick,
            on_fixed=self._sig_fixed.emit,
            on_reselect=self._sig_reselect.emit,
            on_quick=self._sig_quick.emit,
        )
        try:
            self.hotkeys.start()
        except Exception as exc:
            self.tray.notify("Lỗi phím tắt toàn cục", str(exc))

    def _on_toggle_original(self, visible: bool) -> None:
        self.config.show_original_text = visible
        save_config(self.config)

    def toggle_region_frame(self) -> None:
        region = self.config.saved_region_tuple()
        if region is None:
            self._frame_enabled = False
            self.toolbar.set_frame_checked(False)
            return
        self._frame_enabled = not self._frame_enabled
        self.toolbar.set_frame_checked(self._frame_enabled)
        if self._frame_enabled:
            self.region_frame.show_region(*region)
        else:
            self.region_frame.hide()

    def trigger_fixed_mode(self) -> None:
        """Ctrl+Shift+D: open bar & select region first time; re-translate if active."""
        if not self.toolbar.isVisible():
            self.toolbar.show()
            self.toolbar.raise_()
            if self.config.saved_region_tuple() is None:
                self.start_reselect_fixed_region()
                return
            self.translate_fixed_region()
            return

        if self.config.saved_region_tuple() is None:
            self.start_reselect_fixed_region()
            return

        self.translate_fixed_region()

    def start_reselect_fixed_region(self) -> None:
        """Ctrl+Shift+S: select (or re-select) the pinned fixed translation region."""
        if self.snip_overlay.isVisible():
            return
        self._snip_mode = "fixed"
        self.region_frame.hide()
        if not self.toolbar.isVisible():
            self.toolbar.show()
        self.snip_overlay.begin(
            "EN → VI",
            hint="Kéo chọn VÙNG DỊCH CỐ ĐỊNH (Alt+Shift+D dịch lại · Alt+Shift+S chọn lại) • Esc hủy",
        )

    def start_quick_translate(self) -> None:
        """Ctrl+Shift+Q: one-off quick capture without altering saved fixed region."""
        if self.snip_overlay.isVisible():
            return
        self._snip_mode = "quick"
        self.snip_overlay.begin(
            "EN → VI",
            hint="Dịch nhanh (EN → VI) — kéo chọn vùng bất kỳ • Esc hủy",
        )

    def translate_fixed_region(self) -> None:
        region = self.config.saved_region_tuple()
        if region is None:
            self.start_reselect_fixed_region()
            return

        was_frame_visible = self.region_frame.isVisible()
        need_hide = was_frame_visible and not self.region_frame.excluded_from_capture
        if need_hide:
            self.region_frame.hide()
            self.app.processEvents()
            import time

            time.sleep(0.06)

        try:
            img = capture_region(*region)
        except Exception as exc:
            if need_hide and self._frame_enabled:
                self.region_frame.show_region(*region)
            self.toolbar.set_status(f"Lỗi chụp: {exc}")
            return

        if need_hide and self._frame_enabled:
            self.region_frame.show_region(*region)

        img_hash = image_signature(img)
        if (
            self._last_fixed_result is not None
            and img_hash == self._last_fixed_hash
        ):
            self.toolbar.display_result(self._last_fixed_result, cached=True)
            return

        self._run_worker(img, mode="fixed", screen_rect=region, img_hash=img_hash)

    def close_fixed_session(self) -> None:
        """Closing the floating bar closes the frame and clears the fixed region."""
        self._frame_enabled = False
        self._last_fixed_hash = ""
        self._last_fixed_result = None
        self.config.saved_region = None
        save_config(self.config)
        self.region_frame.hide()
        self.toolbar.reset_view()
        self.toolbar.set_has_region(False)
        self.toolbar.hide()

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        if self._snip_mode == "fixed":
            self.config.saved_region = [left, top, width, height]
            save_config(self.config)
            self._last_fixed_hash = ""
            self._last_fixed_result = None
            self.toolbar.set_has_region(True)
            if not self.toolbar.isVisible():
                self.toolbar.show()
            if self._frame_enabled:
                self.region_frame.show_region(left, top, width, height)
            try:
                img = capture_region(left, top, width, height)
            except Exception as exc:
                self.toolbar.set_status(f"Lỗi chụp: {exc}")
                return
            img_hash = image_signature(img)
            self._run_worker(
                img,
                mode="fixed",
                screen_rect=(left, top, width, height),
                img_hash=img_hash,
            )
            return

        # Quick translate (one-off)
        try:
            img = capture_region(left, top, width, height)
        except Exception as exc:
            self.tray.notify("Lỗi chụp màn hình", str(exc))
            return
        self._run_worker(
            img,
            mode="quick",
            screen_rect=(left, top, width, height),
            img_hash="",
        )

    def _run_worker(
        self,
        image: Image.Image,
        mode: str,
        screen_rect: Optional[Tuple[int, int, int, int]],
        img_hash: str,
    ) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            return

        if mode == "fixed":
            self.toolbar.set_status("Đang xử lý...")

        worker = OcrTranslateWorker(
            image=image,
            mode=mode,
            ocr_backend=self.config.ocr_backend,
            readinvoice_server_url=self.config.readinvoice_server_url,
            embedded_engine=self.ocr_engine,
            translator=self.translator,
            screen_rect=screen_rect,
            merge_paragraphs=self.config.merge_paragraphs,
            img_hash=img_hash,
            parent=self,
        )
        if mode == "fixed":
            worker.status.connect(self.toolbar.set_status)
        worker.finished_ok.connect(self._on_pipeline_done)
        worker.failed.connect(self._on_pipeline_error)
        self._active_worker = worker
        worker.start()

    def _on_pipeline_done(self, result: PipelineResult) -> None:
        if result.mode == "fixed":
            self._last_fixed_hash = result.image_hash
            self._last_fixed_result = result
            if not self.toolbar.isVisible():
                self.toolbar.show()
            self.toolbar.display_result(result, cached=False)
            return

        if not result.lines:
            self.tray.notify("Không thấy chữ", "Không phát hiện văn bản trong vùng chọn.")
            return
        self.quick_popup.display_result(result)

    def _on_pipeline_error(self, message: str) -> None:
        if self.toolbar.isVisible():
            self.toolbar.set_status(f"Lỗi: {message}")
        self.tray.notify("Lỗi OCR / Dịch", message)
        QMessageBox.warning(None, "ScreenTranslate — Lỗi", message)

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.config)
        if dlg.exec():
            new_cfg = dlg.to_config()
            hotkeys_changed = (
                new_cfg.hotkey_fixed != self.config.hotkey_fixed
                or new_cfg.hotkey_reselect != self.config.hotkey_reselect
                or new_cfg.hotkey_quick != self.config.hotkey_quick
            )
            translator_changed = (
                new_cfg.translator_backend != self.config.translator_backend
            )
            self.config = new_cfg
            self.ocr_engine.upscale_min_width = self.config.upscale_min_width
            self.ocr_engine.backend = self.config.ocr_backend
            if translator_changed:
                self.translator = _build_translator(self.config)
            self.quick_popup.set_keep_on_top(self.config.keep_on_top)
            save_config(self.config)
            self.tray.refresh_hotkeys(
                self.config.hotkey_fixed, self.config.hotkey_quick
            )
            if hotkeys_changed:
                try:
                    self.hotkeys.update(
                        self.config.hotkey_fixed,
                        self.config.hotkey_reselect,
                        self.config.hotkey_quick,
                    )
                except Exception as exc:
                    self.tray.notify("Lỗi cập nhật phím tắt", str(exc))

    def shutdown(self) -> None:
        self.hotkeys.stop()
        self.region_frame.hide()
        self.toolbar.hide()
        self.quick_popup.hide()
        self.tray.hide()
        self.app.quit()
