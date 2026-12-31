"""Unit tests for translator.base and translator.argos_engine."""

from translator.argos_engine import ArgosTranslator
from translator.base import should_skip_translation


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
