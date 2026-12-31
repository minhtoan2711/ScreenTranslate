"""Background QThread worker for OCR + fast batched translation."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PIL import Image
from PyQt6.QtCore import QThread, pyqtSignal

from ocr.engine import EmbeddedOcrEngine, OcrResult
from ocr.geometry import merge_lines_into_paragraphs
from ocr.readinvoice_client import ReadInvoiceOcrClient
from translator.base import TranslatorBase


@dataclass
class TranslatedLine:
    """Single OCR line paired with its translated text."""

    original: str
    translated: str
    bbox: Tuple[int, int, int, int]
    confidence: float = 1.0


@dataclass
class PipelineResult:
    """Combined OCR + translation output passed to Popup or Overlay UI."""

    image: Image.Image
    screen_rect: Optional[Tuple[int, int, int, int]]
    direction: str
    lines: List[TranslatedLine]
    raw_original: str
    raw_translated: str
    engine: str
    elapsed_sec: float
    has_bboxes: bool
    merged_paragraphs: bool = True


class OcrTranslateWorker(QThread):
    """Runs OCR extraction and batched translation in a background thread."""

    status = pyqtSignal(str)
    finished_ok = pyqtSignal(object)  # PipelineResult
    failed = pyqtSignal(str)

    def __init__(
        self,
        image: Image.Image,
        direction: str,
        ocr_backend: str,
        readinvoice_server_url: str,
        embedded_engine: EmbeddedOcrEngine,
        translator: TranslatorBase,
        screen_rect: Optional[Tuple[int, int, int, int]] = None,
        merge_paragraphs: bool = True,
        display_mode: str = "popup",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.image = image
        self.direction = direction
        self.ocr_backend = ocr_backend
        self.readinvoice_server_url = readinvoice_server_url
        self.embedded_engine = embedded_engine
        self.translator = translator
        self.screen_rect = screen_rect
        self.merge_paragraphs = merge_paragraphs
        self.display_mode = display_mode

    def _run_ocr(self, src_lang: str) -> OcrResult:
        if self.ocr_backend == "readinvoice_server":
            client = ReadInvoiceOcrClient(self.readinvoice_server_url)
            if client.health_check():
                self.status.emit("Đang đọc chữ qua ReadInvoice server...")
                return client.extract_lines(self.image, lang=src_lang)
            self.status.emit("Không thấy ReadInvoice server — dùng PP-OCR ONNX...")

        self.status.emit("Đang đọc chữ (PP-OCR ONNX)...")
        return self.embedded_engine.extract_lines(self.image, lang=src_lang)

    def run(self) -> None:
        t0 = time.time()
        try:
            src_lang, dst_lang = self.direction.split("-", 1)
            ocr_result = self._run_ocr(src_lang)

            if not ocr_result.lines:
                self.finished_ok.emit(
                    PipelineResult(
                        image=self.image,
                        screen_rect=self.screen_rect,
                        direction=self.direction,
                        lines=[],
                        raw_original="",
                        raw_translated="",
                        engine=ocr_result.engine,
                        elapsed_sec=round(time.time() - t0, 2),
                        has_bboxes=ocr_result.has_bboxes,
                        merged_paragraphs=self.merge_paragraphs,
                    )
                )
                return

            self.status.emit(
                f"Đang dịch ({src_lang.upper()} → {dst_lang.upper()})..."
            )
            originals = [l.text for l in ocr_result.lines]

            if self.display_mode == "popup" and self.merge_paragraphs:
                # Merge soft-wrapped lines into paragraphs for accurate context + 1 HTTP call
                paragraphs = merge_lines_into_paragraphs(originals)
                tr_paragraphs = self.translator.translate_lines(
                    paragraphs, source=src_lang, target=dst_lang
                )
                raw_original = "\n\n".join(paragraphs)
                raw_translated = "\n\n".join(tr_paragraphs)
                paired = [
                    TranslatedLine(
                        original=line.text,
                        translated=tr_paragraphs[0] if idx == 0 and tr_paragraphs else "",
                        bbox=line.bbox,
                        confidence=line.confidence,
                    )
                    for idx, line in enumerate(ocr_result.lines)
                ]
            else:
                translated_texts = self.translator.translate_lines(
                    originals, source=src_lang, target=dst_lang
                )
                raw_original = ocr_result.raw_text
                raw_translated = "\n".join(translated_texts)
                paired = [
                    TranslatedLine(
                        original=line.text,
                        translated=tr_text,
                        bbox=line.bbox,
                        confidence=line.confidence,
                    )
                    for line, tr_text in zip(ocr_result.lines, translated_texts)
                ]

            self.finished_ok.emit(
                PipelineResult(
                    image=self.image,
                    screen_rect=self.screen_rect,
                    direction=self.direction,
                    lines=paired,
                    raw_original=raw_original,
                    raw_translated=raw_translated,
                    engine=ocr_result.engine,
                    elapsed_sec=round(time.time() - t0, 2),
                    has_bboxes=ocr_result.has_bboxes,
                    merged_paragraphs=self.merge_paragraphs,
                )
            )
        except Exception as exc:
            self.failed.emit(str(exc))
