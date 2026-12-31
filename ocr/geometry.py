"""Geometry helpers ported and upgraded from ReadInvoice-Offline/ocr-server/server.py.

Upgrades over the original server:
1. Preserves merged bounding boxes (x1, y1, x2, y2) for every grouped line so
   the desktop app can draw translated text overlays accurately.
2. Tracks average recognition confidence per line.
3. Supports scaling bounding boxes back to the original image dimensions when
   small screenshots are upscaled before detection.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Sequence, Tuple

from PIL import Image

Box = Sequence[Sequence[float]]


@dataclass
class OcrLine:
    """Single detected text line with bounding box in original image coordinates."""

    text: str
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float = 1.0


def crop_box_to_pil(img: Image.Image, box: Box, pad: int = 3) -> Image.Image:
    """Crop a polygon bounding box from a PIL image with optional padding."""
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    x1 = max(0, int(min(xs)) - pad)
    y1 = max(0, int(min(ys)) - pad)
    x2 = min(img.width, int(max(xs)) + pad)
    y2 = min(img.height, int(max(ys)) + pad)
    if x2 <= x1 or y2 <= y1:
        return img
    return img.crop((x1, y1, x2, y2))


def box_to_rect(box: Box) -> Tuple[float, float, float, float]:
    """Convert a polygon box into an axis-aligned rectangle (x1, y1, x2, y2)."""
    xs = [float(p[0]) for p in box]
    ys = [float(p[1]) for p in box]
    return min(xs), min(ys), max(xs), max(ys)


def upscale_if_small(
    img: Image.Image, min_width: int = 1400, max_scale: float = 2.0
) -> Tuple[Image.Image, float]:
    """Upscale small screenshots slightly so PaddleOCR detects thin strokes better.

    Returns (possibly_resized_image, scale_factor).
    """
    if min_width <= 0 or img.width >= min_width or img.width <= 0:
        return img, 1.0
    scale = min(max_scale, 1600.0 / max(1, img.width))
    if scale <= 1.01:
        return img, 1.0
    resized = img.resize(
        (int(round(img.width * scale)), int(round(img.height * scale))),
        Image.Resampling.LANCZOS,
    )
    return resized, scale


def group_boxes_into_lines_with_bbox(
    items: Iterable[Tuple[Box, str] | Tuple[Box, str, float]],
    scale: float = 1.0,
) -> List[OcrLine]:
    """Group polygon boxes on the same horizontal baseline into ordered OcrLines.

    Matches ReadInvoice-Offline's row-clustering tolerance while preserving the
    union bounding box and average confidence for each resulting line.
    """
    enriched = []
    for item in items:
        if len(item) == 2:
            box, text = item
            conf = 1.0
        else:
            box, text, conf = item
        if not text or not text.strip():
            continue
        x1, y1, x2, y2 = box_to_rect(box)
        cy = (y1 + y2) / 2.0
        height = max(1.0, y2 - y1)
        enriched.append((cy, x1, y1, x2, y2, height, text.strip(), float(conf)))

    enriched.sort(key=lambda t: t[0])

    # Each row: [row_cy, row_max_h, list_of_cols]
    rows: List[Tuple[float, float, list]] = []
    for entry in enriched:
        cy, x1, y1, x2, y2, h, text, conf = entry
        placed = False
        for i, (row_y, row_h, cols) in enumerate(rows):
            tol = max(10.0, min(row_h, h) * 0.55)
            if abs(cy - row_y) <= tol:
                cols.append((x1, y1, x2, y2, text, conf))
                new_y = (row_y * (len(cols) - 1) + cy) / len(cols)
                rows[i] = (new_y, max(row_h, h), cols)
                placed = True
                break
        if not placed:
            rows.append((cy, h, [(x1, y1, x2, y2, text, conf)]))

    inv = 1.0 / scale if scale and scale > 0 else 1.0
    lines: List[OcrLine] = []
    for _, _, cols in rows:
        cols.sort(key=lambda c: c[0])
        merged_text = " ".join(c[4] for c in cols)
        lx1 = int(round(min(c[0] for c in cols) * inv))
        ly1 = int(round(min(c[1] for c in cols) * inv))
        lx2 = int(round(max(c[2] for c in cols) * inv))
        ly2 = int(round(max(c[3] for c in cols) * inv))
        avg_conf = sum(c[5] for c in cols) / len(cols)
        lines.append(
            OcrLine(
                text=merged_text,
                bbox=(max(0, lx1), max(0, ly1), max(lx1, lx2), max(ly1, ly2)),
                confidence=round(avg_conf, 4),
            )
        )
    return lines


def merge_lines_into_paragraphs(lines: Sequence[str]) -> List[str]:
    """Join soft-wrapped lines into coherent paragraphs for better translation context.

    Keeps intentional paragraph breaks when a line ends with sentence-ending
    punctuation (. ! ? : ; …) or is a short standalone header.
    """
    paragraphs: List[str] = []
    buffer: List[str] = []

    def _flush() -> None:
        if buffer:
            joined = " ".join(part.strip() for part in buffer if part.strip())
            # Repair common hyphenated line wraps like "hy-\nphen"
            joined = joined.replace("- ", "") if joined.endswith("-") else joined
            if joined:
                paragraphs.append(joined)
            buffer.clear()

    sentence_end = (".", "!", "?", ":", ";", "…", "。", "！", "？")
    for raw in lines:
        line = (raw or "").strip()
        if not line:
            _flush()
            continue
        if buffer and buffer[-1].endswith("-") and len(buffer[-1]) > 1:
            buffer[-1] = buffer[-1][:-1] + line
        else:
            buffer.append(line)

        if line.endswith(sentence_end):
            _flush()

    _flush()
    return paragraphs

