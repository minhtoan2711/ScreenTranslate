"""Background QThread worker for fast OCR, layout detection, and batched translation."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from PIL import Image
from PyQt6.QtCore import QThread, pyqtSignal

from ocr.engine import EmbeddedOcrEngine, OcrResult
from ocr.geometry import detect_layout_columns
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
    """Combined OCR + layout + translation output."""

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
    columns: int = 1
    original_rows: List[List[str]] = field(default_factory=list)
    translated_rows: List[List[str]] = field(default_factory=list)


class OcrTranslateWorker(QThread):
    """Runs OCR extraction, column detection, and single-batch translation."""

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
                        ocr_sec=round(ocr_result.elapsed_sec, 2),
                        image_hash=self.img_hash,
                    )
                )
                return

            self.status.emit("Đang dịch...")
            layout = detect_layout_columns(
                ocr_result.lines, merge_paragraphs=self.merge_paragraphs
            )

            # Flatten non-empty cells into a single batch HTTP call
            flat_texts: List[str] = []
            positions: List[Tuple[int, int]] = []
            for r_idx, row in enumerate(layout.rows):
                for c_idx, cell in enumerate(row):
                    if cell.strip():
                        flat_texts.append(cell)
                        positions.append((r_idx, c_idx))

            t_tr0 = time.time()
            flat_translated = self.translator.translate_lines(
                flat_texts, source="en", target="vi"
            )
            tr_sec = round(time.time() - t_tr0, 2)
            tr_engine = getattr(self.translator, "last_engine_name", "Google")

            tr_rows: List[List[str]] = [
                ["" for _ in row] for row in layout.rows
            ]
            for (r_idx, c_idx), tr_text in zip(positions, flat_translated):
                tr_rows[r_idx][c_idx] = tr_text

            if layout.columns == 1:
                sep = "\n\n" if self.merge_paragraphs else "\n"
                raw_original = sep.join(row[0] for row in layout.rows if row[0])
                raw_translated = sep.join(row[0] for row in tr_rows if row[0])
            else:
                raw_original = "\n".join(
                    " | ".join(c for c in row if c) for row in layout.rows
                )
                raw_translated = "\n".join(
                    " | ".join(c for c in row if c) for row in tr_rows
                )

            paired = [
                TranslatedLine(
                    original=line.text,
                    translated="",
                    bbox=line.bbox,
                    confidence=line.confidence,
                )
                for line in ocr_result.lines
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
                    columns=layout.columns,
                    original_rows=layout.rows,
                    translated_rows=tr_rows,
                )
            )
        except Exception as exc:
            self.failed.emit(str(exc))
