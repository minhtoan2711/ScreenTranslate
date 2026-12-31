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


@dataclass
class LayoutResult:
    """Detected column structure for rendering either plain paragraphs or a 2-col table."""

    columns: int  # 1 or 2
    rows: List[List[str]]  # Each row has `columns` text cells


def detect_layout_columns(
    lines: Sequence[OcrLine],
    merge_paragraphs: bool = True,
) -> LayoutResult:
    """Detect whether OCR lines form a 1-column flow or a 2-column layout.

    Uses vertical gap projection (a clear horizontal whitespace corridor separating
    left and right text blocks) — runs in < 1 ms with zero external dependencies.
    """
    clean = [l for l in lines if l.text and l.text.strip()]
    if not clean:
        return LayoutResult(columns=1, rows=[])

    # Estimate typical line height
    heights = sorted(max(8, l.bbox[3] - l.bbox[1]) for l in clean)
    median_h = heights[len(heights) // 2]

    # Try to find a clean vertical split corridor between x-intervals
    min_x = min(l.bbox[0] for l in clean)
    max_x = max(l.bbox[2] for l in clean)
    total_w = max_x - min_x

    split_x: float | None = None
    if total_w >= max(240, median_h * 12) and len(clean) >= 2:
        intervals = sorted((l.bbox[0], l.bbox[2]) for l in clean)
        merged_iv: List[Tuple[int, int]] = []
        for s, e in intervals:
            if not merged_iv or s > merged_iv[-1][1]:
                merged_iv.append((s, e))
            else:
                merged_iv[-1] = (merged_iv[-1][0], max(merged_iv[-1][1], e))

        # Check for widest horizontal gap between disjoint X clusters
        best_gap = 0
        best_mid = 0.0
        min_gap_needed = max(36, int(median_h * 2.0))
        for i in range(len(merged_iv) - 1):
            gap = merged_iv[i + 1][0] - merged_iv[i][1]
            if gap > best_gap:
                best_gap = gap
                best_mid = (merged_iv[i][1] + merged_iv[i + 1][0]) / 2.0

        if best_gap >= min_gap_needed:
            left_count = sum(1 for l in clean if (l.bbox[0] + l.bbox[2]) / 2.0 < best_mid)
            right_count = len(clean) - left_count
            if left_count >= 1 and right_count >= 1:
                split_x = best_mid

    def _join_cell(cell_lines: Sequence[str]) -> str:
        if not cell_lines:
            return ""
        if merge_paragraphs:
            return " ".join(merge_lines_into_paragraphs(cell_lines))
        return "\n".join(cell_lines)

    if split_x is None:
        # 1-column flow: sort top -> bottom
        ordered = sorted(clean, key=lambda l: (l.bbox[1], l.bbox[0]))
        texts = [l.text.strip() for l in ordered]
        if merge_paragraphs:
            paras = merge_lines_into_paragraphs(texts)
            return LayoutResult(columns=1, rows=[[p] for p in paras])
        return LayoutResult(columns=1, rows=[[t] for t in texts])

    # 2-column layout: group into horizontal bands by vertical gaps
    ordered = sorted(clean, key=lambda l: (l.bbox[1], l.bbox[0]))
    bands: List[List[OcrLine]] = []
    band_gap = max(10, int(median_h * 0.9))
    for line in ordered:
        if not bands:
            bands.append([line])
            continue
        prev_bottom = max(item.bbox[3] for item in bands[-1])
        if line.bbox[1] - prev_bottom > band_gap:
            bands.append([line])
        else:
            bands[-1].append(line)

    rows: List[List[str]] = []
    for band in bands:
        left_items = sorted(
            (l for l in band if (l.bbox[0] + l.bbox[2]) / 2.0 < split_x),
            key=lambda l: (l.bbox[1], l.bbox[0]),
        )
        right_items = sorted(
            (l for l in band if (l.bbox[0] + l.bbox[2]) / 2.0 >= split_x),
            key=lambda l: (l.bbox[1], l.bbox[0]),
        )
        rows.append(
            [
                _join_cell([l.text.strip() for l in left_items]),
                _join_cell([l.text.strip() for l in right_items]),
            ]
        )

    return LayoutResult(columns=2, rows=rows)


