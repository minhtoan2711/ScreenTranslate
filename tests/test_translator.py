"""Unit tests for translator.base, OnlineTranslator, and optional ArgosTranslator."""

from unittest.mock import MagicMock

from translator.argos_engine import ArgosTranslator
from translator.base import should_skip_translation
from translator.online_engine import OnlineTranslator


class _FakeLang:
    def __init__(self, code: str, targets: set[str]):
        self.code = code
        self._targets = targets

    def get_translation(self, other: "_FakeLang"):
        return object() if other.code in self._targets else None


class _FakeArgos:
    def __init__(self):
        self.calls = 0

    def get_installed_languages(self):
        return [
            _FakeLang("en", {"vi"}),
            _FakeLang("vi", {"en"}),
        ]

    def translate(self, text: str, src: str, dst: str) -> str:
        self.calls += 1
        return f"[{src}->{dst}] {text}"


def test_should_skip_translation():
    assert should_skip_translation("") is True
    assert should_skip_translation("   ") is True
    assert should_skip_translation("123,456.00") is True
    assert should_skip_translation("https://example.com/a") is True
    assert should_skip_translation("Total: 500") is False
    assert should_skip_translation("Xin chào") is False


def test_online_translator_parses_response_and_caches():
    fake_resp = MagicMock()
    fake_resp.raise_for_status.return_value = None
    fake_resp.json.return_value = [
        [["Xin chào ", "Hello ", None, None], ["thế giới", "world", None, None]],
        None,
        "en",
    ]
    fake_get = MagicMock(return_value=fake_resp)

    tr = OnlineTranslator(cache_size=32, http_get=fake_get)
    assert tr.is_ready("en", "vi") is True

    out1 = tr.translate("Hello world", "en", "vi")
    out2 = tr.translate("Hello world", "en", "vi")
    assert out1 == "Xin chào thế giới"
    assert out2 == out1
    assert fake_get.call_count == 1

    # Pure numbers are skipped without HTTP call
    assert tr.translate("2026-12-31", "en", "vi") == "2026-12-31"
    assert fake_get.call_count == 1


def test_online_translator_batches_multiple_lines():
    fake_resp = MagicMock()
    fake_resp.raise_for_status.return_value = None
    fake_resp.json.return_value = [
        [["Xin chào\n<<<STSEP>>>\nTạm biệt", "Hello\n<<<STSEP>>>\nGoodbye", None, None]],
        None,
        "en",
    ]
    fake_get = MagicMock(return_value=fake_resp)

    tr = OnlineTranslator(cache_size=32, http_get=fake_get)
    out = tr.translate_lines(["Hello", "123", "Goodbye"], "en", "vi")
    assert out == ["Xin chào", "123", "Tạm biệt"]
    assert fake_get.call_count == 1


def test_argos_translator_uses_lru_cache_and_skips_numbers():
    fake = _FakeArgos()
    tr = ArgosTranslator(cache_size=32, backend_loader=lambda: fake)

    assert tr.is_ready("en", "vi") is True
    assert tr.is_ready("en", "ja") is False

    out1 = tr.translate("Hello", "en", "vi")
    out2 = tr.translate("Hello", "en", "vi")
    assert out1 == "[en->vi] Hello"
    assert out2 == out1
    assert fake.calls == 1

    lines = tr.translate_lines(["100,000", "Hello", "World"], "en", "vi")
    assert lines == ["100,000", "[en->vi] Hello", "[en->vi] World"]
    assert fake.calls == 2


def test_edge_translator_caches_token_and_batches():
    from translator.edge_engine import EdgeTranslator

    auth_resp = MagicMock(text="fake-token")
    auth_resp.raise_for_status.return_value = None
    fake_get = MagicMock(return_value=auth_resp)

    post_resp = MagicMock(status_code=200)
    post_resp.raise_for_status.return_value = None
    post_resp.json.return_value = [
        {"translations": [{"text": "Xin chào\n<<<STSEP>>>\nTạm biệt"}]}
    ]
    fake_post = MagicMock(return_value=post_resp)

    fallback = MagicMock()
    tr = EdgeTranslator(
        http_get=fake_get, http_post=fake_post, fallback=fallback
    )
    out = tr.translate_lines(["Hello", "Goodbye"], "en", "vi")
    assert out == ["Xin chào", "Tạm biệt"]
    assert tr.last_engine_name == "Edge"
    assert fake_get.call_count == 1
    assert fake_post.call_count == 1
    assert fallback.translate_lines.call_count == 0


def test_edge_translator_falls_back_to_google_on_error():
    from translator.edge_engine import EdgeTranslator

    fake_get = MagicMock(side_effect=RuntimeError("network error"))
    fallback = MagicMock()
    fallback.translate.return_value = "Xin chào (Google)"

    tr = EdgeTranslator(http_get=fake_get, fallback=fallback)
    out = tr.translate("Hello", "en", "vi")
    assert out == "Xin chào (Google)"
    assert tr.last_engine_name == "Google"
