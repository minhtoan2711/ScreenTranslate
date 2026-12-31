"""Unit tests for lightweight PaddleOCR-only engine and ReadInvoiceOcrClient."""

from unittest.mock import MagicMock, patch

from PIL import Image

from ocr.engine import EmbeddedOcrEngine
from ocr.readinvoice_client import ReadInvoiceOcrClient


class _FakePaddleModel:
    def __init__(self, entries):
        self._entries = entries

    def ocr(self, _img, det=True, rec=True, cls=False):
        return [self._entries]


def test_embedded_engine_routes_en_and_vi_paddle_models():
    box1 = [[10, 10], [100, 10], [100, 30], [10, 30]]
    loaded_langs = []

    def _loader(lang: str):
        loaded_langs.append(lang)
        if lang == "vi":
            return _FakePaddleModel([[box1, ("Xin chào thế giới", 0.94)]])
        return _FakePaddleModel([[box1, ("Press Enter to start", 0.98)]])

    engine = EmbeddedOcrEngine(upscale_min_width=0, paddle_loader=_loader)
    img = Image.new("RGB", (400, 200), color="white")

    en_res = engine.extract_lines(img, lang="en")
    assert en_res.has_bboxes is True
    assert en_res.raw_text == "Press Enter to start"
    assert en_res.lines[0].bbox == (10, 10, 100, 30)
    assert en_res.lines[0].confidence == 0.98
    assert en_res.engine == "PaddleOCR (EN)"

    vi_res = engine.extract_lines(img, lang="vi")
    assert vi_res.has_bboxes is True
    assert vi_res.raw_text == "Xin chào thế giới"
    assert vi_res.lines[0].confidence == 0.94
    assert vi_res.engine == "PaddleOCR (VI)"

    # Lazy loading caches per language
    engine.extract_lines(img, lang="en")
    assert loaded_langs == ["en", "vi"]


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
