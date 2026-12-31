"""Background QThread worker for fast OCR + batched translation + image hashing."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PIL import Image
from PyQt6.QtCore import QThread, pyqtSignal

from ocr.engine import EmbeddedOcrEngine, OcrResult
from ocr.geometry import merge_lines_into_paragraphs
from ocr.readinvoice_client import ReadInvoiceOcrClient
from translator.base import TranslatorBase


def image_signature(image: Image.Image) -> str:
    """Compute a very fast perceptual MD5 hash from a 64x32 grayscale thumbnail."""
    thumb = image.convert("L").resize((64, 32), Image.Resampling.NEAREST)
    return hashlib.md5(thumb.tobytes()).hexdigest()


@dataclass
class TranslatedLine:
    original: str
    translated: str
    bbox: Tuple[int, int, int, int]
    confidence: float = 1.0


@dataclass
class PipelineResult:
    """Combined OCR + translation output."""

    image: Image.Image
    screen_rect: Optional[Tuple[int, int, int, int]]
    mode: str  # "fixed" | "quick"
    lines: List[TranslatedLine]
    raw_original: str
    raw_translated: str
    ocr_engine: str
    translator_engine: str
    elapsed_sec: float
    ocr_sec: float = 0.0
    translate_sec: float = 0.0
    image_hash: str = ""


class OcrTranslateWorker(QThread):
    """Runs OCR extraction and batched translation off the Qt main thread."""

    status = pyqtSignal(str)
    finished_ok = pyqtSignal(object)  # PipelineResult
    failed = pyqtSignal(str)

    def __init__(
        self,
        image: Image.Image,
        mode: str,
        ocr_backend: str,
        readinvoice_server_url: str,
        embedded_engine: EmbeddedOcrEngine,
        translator: TranslatorBase,
        screen_rect: Optional[Tuple[int, int, int, int]] = None,
        merge_paragraphs: bool = True,
        img_hash: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.image = image
        self.mode = mode
        self.ocr_backend = ocr_backend
        self.readinvoice_server_url = readinvoice_server_url
        self.embedded_engine = embedded_engine
        self.translator = translator
        self.screen_rect = screen_rect
        self.merge_paragraphs = merge_paragraphs
        self.img_hash = img_hash

    def _run_ocr(self) -> OcrResult:
        if self.ocr_backend == "readinvoice_server":
            client = ReadInvoiceOcrClient(self.readinvoice_server_url)
            if client.health_check():
                self.status.emit("Đang đọc chữ (ReadInvoice)...")
                return client.extract_lines(self.image, lang="en")
            self.status.emit("Đang đọc chữ...")
        else:
            self.status.emit("Đang đọc chữ...")
        return self.embedded_engine.extract_lines(self.image, lang="en")

    def run(self) -> None:
        t0 = time.time()
        try:
            ocr_result = self._run_ocr()
            if not ocr_result.lines:
                self.finished_ok.emit(
                    PipelineResult(
                        image=self.image,
                        screen_rect=self.screen_rect,
                        mode=self.mode,
                        lines=[],
                        raw_original="",
                        raw_translated="",
                        ocr_engine=ocr_result.engine,
                        translator_engine="—",
                        elapsed_sec=round(time.time() - t0, 2),
                        image_hash=self.img_hash,
                    )
                )
                return

            self.status.emit("Đang dịch...")
            originals = [l.text for l in ocr_result.lines]
            if self.merge_paragraphs:
                units = merge_lines_into_paragraphs(originals)
                sep = "\n\n"
            else:
                units = originals
                sep = "\n"

            t_tr0 = time.time()
            tr_units = self.translator.translate_lines(
                units, source="en", target="vi"
            )
            tr_sec = round(time.time() - t_tr0, 2)
            tr_engine = getattr(self.translator, "last_engine_name", "Google")
            raw_original = sep.join(units)
            raw_translated = sep.join(tr_units)

            paired = [
                TranslatedLine(
                    original=line.text,
                    translated=tr_units[0] if idx == 0 and tr_units else "",
                    bbox=line.bbox,
                    confidence=line.confidence,
                )
                for idx, line in enumerate(ocr_result.lines)
            ]
            self.finished_ok.emit(
                PipelineResult(
                    image=self.image,
                    screen_rect=self.screen_rect,
                    mode=self.mode,
                    lines=paired,
                    raw_original=raw_original,
                    raw_translated=raw_translated,
                    ocr_engine=ocr_result.engine,
                    translator_engine=tr_engine,
                    elapsed_sec=round(time.time() - t0, 2),
                    ocr_sec=round(ocr_result.elapsed_sec, 2),
                    translate_sec=tr_sec,
                    image_hash=self.img_hash,
                )
            )
        except Exception as exc:
            self.failed.emit(str(exc))
