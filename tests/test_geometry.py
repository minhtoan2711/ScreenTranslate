"""Unit tests for ocr.geometry (ported from ReadInvoice-Offline)."""

from PIL import Image

from ocr.geometry import (
    crop_box_to_pil,
    group_boxes_into_lines_with_bbox,
    upscale_if_small,
)


def _rect_box(x1: float, y1: float, x2: float, y2: float):
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def test_group_boxes_sorts_rows_and_columns_and_merges_bbox():
    items = [
        (_rect_box(120, 12, 210, 32), "world", 0.90),
        (_rect_box(10, 10, 90, 30), "Hello", 0.98),
        (_rect_box(10, 70, 150, 94), "Second line", 0.95),
    ]
    lines = group_boxes_into_lines_with_bbox(items, scale=1.0)
    assert len(lines) == 2

    assert lines[0].text == "Hello world"
    assert lines[0].bbox == (10, 10, 210, 32)
    assert abs(lines[0].confidence - 0.94) < 1e-3

    assert lines[1].text == "Second line"
    assert lines[1].bbox == (10, 70, 150, 94)


def test_group_boxes_scales_bbox_back_to_original_coords():
    items = [(_rect_box(20, 40, 220, 80), "Invoice", 0.99)]
    lines = group_boxes_into_lines_with_bbox(items, scale=2.0)
    assert len(lines) == 1
    assert lines[0].bbox == (10, 20, 110, 40)


def test_group_boxes_skips_blank_text():
    items = [
        (_rect_box(0, 0, 50, 20), "   ", 0.5),
        (_rect_box(60, 0, 120, 20), "OK", 0.9),
    ]
    lines = group_boxes_into_lines_with_bbox(items)
    assert len(lines) == 1
    assert lines[0].text == "OK"


def test_crop_box_to_pil_respects_padding_and_bounds():
    img = Image.new("RGB", (100, 60), color=(255, 255, 255))
    cropped = crop_box_to_pil(img, _rect_box(10, 10, 30, 25), pad=5)
    assert cropped.size == (30, 25)

    edge = crop_box_to_pil(img, _rect_box(0, 0, 10, 10), pad=5)
    assert edge.size == (15, 15)


def test_upscale_if_small():
    small = Image.new("RGB", (800, 400))
    out, scale = upscale_if_small(small, min_width=1400, max_scale=2.0)
    assert scale == 2.0
    assert out.size == (1600, 800)

    large = Image.new("RGB", (1800, 900))
    out2, scale2 = upscale_if_small(large, min_width=1400)
    assert scale2 == 1.0
    assert out2.size == (1800, 900)


def test_merge_lines_into_paragraphs():
    from ocr.geometry import merge_lines_into_paragraphs

    raw_lines = [
        "Trump convenes Cabinet officials",
        "as he seriously mulls new Iran",
        "strikes.",
        "Second paragraph starts",
        "here and continues.",
    ]
    merged = merge_lines_into_paragraphs(raw_lines)
    assert merged == [
        "Trump convenes Cabinet officials as he seriously mulls new Iran strikes.",
        "Second paragraph starts here and continues.",
    ]


def test_detect_layout_single_column():
    from ocr.geometry import OcrLine, detect_layout_columns

    lines = [
        OcrLine("CNN Exclusive", (20, 10, 180, 28)),
        OcrLine("CIA recently assessed", (20, 34, 210, 52)),
        OcrLine("Cuban drones.", (20, 58, 160, 76)),
    ]
    layout = detect_layout_columns(lines, merge_paragraphs=True)
    assert layout.columns == 1
    assert layout.rows == [["CNN Exclusive CIA recently assessed Cuban drones."]]


def test_detect_layout_two_columns():
    from ocr.geometry import OcrLine, detect_layout_columns

    lines = [
        OcrLine("just the politics", (20, 100, 180, 120)),
        OcrLine("New York City adds", (290, 100, 480, 120)),
        OcrLine("A growing effort seeks", (20, 126, 200, 146)),
        OcrLine("tightened security.", (290, 126, 460, 146)),
    ]
    layout = detect_layout_columns(lines, merge_paragraphs=True)
    assert layout.columns == 2
    assert len(layout.rows) == 1
    assert layout.rows[0][0] == "just the politics A growing effort seeks"
    assert layout.rows[0][1] == "New York City adds tightened security."
