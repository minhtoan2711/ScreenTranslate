"""OCR package reusing ReadInvoice-Offline's PaddleOCR + VietOCR pipeline."""

from ocr.geometry import OcrLine, crop_box_to_pil, group_boxes_into_lines_with_bbox

__all__ = ["OcrLine", "crop_box_to_pil", "group_boxes_into_lines_with_bbox"]
