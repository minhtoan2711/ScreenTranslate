"""Unit tests for tiered Windows OCR + RapidOCR ONNX fallback and ReadInvoice client."""

from unittest.mock import MagicMock, patch

from PIL import Image

from ocr.engine import EmbeddedOcrEngine
from ocr.geometry import OcrLine
from ocr.readinvoice_client import ReadInvoiceOcrClient


class _FakeRapidOcr:
    def __init__(self, entries):
        self._entries = entries

    def __call__(self, _img, use_cls=False):
        return self._entries, [0.05]


def test_auto_prefers_windows_ocr_when_available():
    win_called = 0
    rapid_called = 0

    def _win_run(_img, _lang):
        nonlocal win_called
        win_called += 1
        return ([OcrLine("Hello world", (5, 5, 120, 28), 1.0)], "Hello world", 0.03)

    def _rapid_loader():
        nonlocal rapid_called
        rapid_called += 1
        return _FakeRapidOcr([])

    engine = EmbeddedOcrEngine(
        backend="auto",
        win_ocr_checker=lambda: True,
        win_ocr_runner=_win_run,
        rapidocr_loader=_rapid_loader,
    )
    img = Image.new("RGB", (300, 100), color="white")
    res = engine.extract_lines(img, lang="en")

    assert res.engine == "Windows OCR"
    assert res.raw_text == "Hello world"
    assert win_called == 1
    assert rapid_called == 0


def test_auto_falls_back_to_rapidocr_when_windows_ocr_fails():
    box1 = [[10, 10], [100, 10], [100, 30], [10, 30]]

    def _win_fail(_img, _lang):
        raise RuntimeError("English OCR pack missing")

    engine = EmbeddedOcrEngine(
        backend="auto",
        win_ocr_checker=lambda: True,
        win_ocr_runner=_win_fail,
        rapidocr_loader=lambda: _FakeRapidOcr([[box1, "Press Enter", 0.98]]),
    )
    img = Image.new("RGB", (300, 100), color="white")
    res = engine.extract_lines(img, lang="en")

    assert res.engine == "PP-OCR ONNX"
    assert res.raw_text == "Press Enter"
    assert res.lines[0].bbox == (10, 10, 100, 30)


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


def test_winocr_extract_lines_supports_dict_from_recognize_pil_sync():
    from ocr.win_ocr import _extract_winocr_lines

    payload = {
        "text": "Hello world\nSecond line",
        "lines": [
            {
                "text": "Hello world",
                "words": [
                    {
                        "text": "Hello",
                        "bounding_rect": {"x": 15, "y": 30, "width": 60, "height": 24},
                    },
                    {
                        "text": "world",
                        "bounding_rect": {"x": 82.5, "y": 30, "width": 67.5, "height": 24},
                    },
                ],
            },
            {
                "text": "Second line",
                "words": [
                    {
                        "text": "Second",
                        "bounding_rect": {"x": 15, "y": 75, "width": 82.5, "height": 24},
                    }
                ],
            },
        ],
    }
    lines = _extract_winocr_lines(payload, scale=1.5)
    assert len(lines) == 2
    assert lines[0].text == "Hello world"
    assert lines[0].bbox == (10, 20, 100, 36)
    assert lines[1].text == "Second line"


def test_winocr_extract_lines_falls_back_to_top_level_text():
    from ocr.win_ocr import _extract_winocr_lines

    payload = {"text": "Line A\nLine B", "lines": []}
    lines = _extract_winocr_lines(payload, scale=1.0)
    assert [l.text for l in lines] == ["Line A", "Line B"]
