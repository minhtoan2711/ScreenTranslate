"""Unit tests for ocr.engine routing and ReadInvoiceOcrClient HTTP adapter."""

from unittest.mock import MagicMock, patch

from PIL import Image

from ocr.engine import EmbeddedOcrEngine
from ocr.readinvoice_client import ReadInvoiceOcrClient


class _FakeDetector:
    def __init__(self, boxes):
        self._boxes = boxes

    def ocr(self, _img, det=True, rec=False, cls=False):
        return [self._boxes]


class _FakeEnRec:
    def __init__(self, outputs):
        self._outputs = iter(outputs)

    def ocr(self, _img, det=False, rec=True, cls=False):
        return [[next(self._outputs)]]


class _FakeViRec:
    def __init__(self, outputs):
        self._outputs = iter(outputs)

    def predict(self, _pil):
        return next(self._outputs)


def test_embedded_engine_routes_en_and_vi_recognizers():
    box1 = [[10, 10], [100, 10], [100, 30], [10, 30]]
    en_rec = _FakeEnRec([("Hello", 0.96)])
    vi_rec = _FakeViRec(["Hóa đơn GTGT"])

    engine = EmbeddedOcrEngine(
        upscale_min_width=0,
        detector_loader=lambda: _FakeDetector([box1]),
        en_recognizer_loader=lambda: en_rec,
        vi_recognizer_loader=lambda: vi_rec,
    )
    img = Image.new("RGB", (400, 200), color="white")

    en_res = engine.extract_lines(img, lang="en")
    assert en_res.has_bboxes is True
    assert en_res.raw_text == "Hello"
    assert en_res.lines[0].bbox == (10, 10, 100, 30)
    assert en_res.lines[0].confidence == 0.96
    assert "EN" in en_res.engine

    vi_res = engine.extract_lines(img, lang="vi")
    assert vi_res.has_bboxes is True
    assert vi_res.raw_text == "Hóa đơn GTGT"
    assert "VietOCR" in vi_res.engine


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
