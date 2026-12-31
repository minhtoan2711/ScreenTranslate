"""Unit tests for RapidOCR ONNX engine and ReadInvoiceOcrClient."""

from unittest.mock import MagicMock, patch

from PIL import Image

from ocr.engine import EmbeddedOcrEngine
from ocr.readinvoice_client import ReadInvoiceOcrClient


class _FakeRapidOcr:
    def __init__(self, entries):
        self._entries = entries

    def __call__(self, _img):
        return self._entries, [0.05]


def test_embedded_engine_runs_rapidocr_onnx_and_preserves_bbox():
    box1 = [[10, 10], [100, 10], [100, 30], [10, 30]]
    box2 = [[10, 55], [160, 55], [160, 75], [10, 75]]
    calls = 0

    def _loader():
        nonlocal calls
        calls += 1
        return _FakeRapidOcr(
            [
                [box1, "Press Enter", 0.98],
                [box2, "to start game", 0.95],
            ]
        )

    engine = EmbeddedOcrEngine(upscale_min_width=0, rapidocr_loader=_loader)
    img = Image.new("RGB", (400, 200), color="white")

    res = engine.extract_lines(img, lang="en")
    assert res.has_bboxes is True
    assert res.engine == "PP-OCR ONNX"
    assert len(res.lines) == 2
    assert res.lines[0].text == "Press Enter"
    assert res.lines[0].bbox == (10, 10, 100, 30)
    assert res.lines[0].confidence == 0.98
    assert res.lines[1].text == "to start game"

    # Lazy singleton reuse
    engine.extract_lines(img, lang="vi")
    assert calls == 1


def test_readinvoice_client_health_and_ocr():
    client = ReadInvoiceOcrClient("http://127.0.0.1:8765/")

    mock_health = MagicMock(status_code=200)
    mock_health.json.return_value = {"ok": True}

    mock_ocr = MagicMock(status_code=200)
    mock_ocr.raise_for_status.return_value = None
    mock_ocr.json.return_value = {
        "ok": True,
        "engine": "PaddleOCR + VietOCR",
        "elapsedSec": 0.42,
        "lines": ["Dòng 1", "Dòng 2"],
        "rawText": "Dòng 1\nDòng 2",
    }

    with patch("ocr.readinvoice_client.requests.get", return_value=mock_health), patch(
        "ocr.readinvoice_client.requests.post", return_value=mock_ocr
    ):
        assert client.health_check() is True
        img = Image.new("RGB", (100, 50), color="white")
        res = client.extract_lines(img, lang="vi")

    assert res.has_bboxes is False
    assert [l.text for l in res.lines] == ["Dòng 1", "Dòng 2"]
    assert res.raw_text == "Dòng 1\nDòng 2"
    assert res.elapsed_sec == 0.42
