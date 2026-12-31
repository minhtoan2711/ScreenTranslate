"""100% offline EN <-> VI translator backed by Argos Translate."""

from __future__ import annotations

from typing import Any, Callable, Optional

from translator.base import TranslatorBase


def _default_argos_module() -> Any:
    import argostranslate.translate as argos_translate

    return argos_translate


class ArgosTranslator(TranslatorBase):
    """Offline translator using locally installed Argos Translate packages."""

    def __init__(
        self,
        cache_size: int = 512,
        backend_loader: Optional[Callable[[], Any]] = None,
    ) -> None:
        super().__init__(cache_size=cache_size)
        self._backend_loader = backend_loader or _default_argos_module
        self._backend: Any = None

    def _get_backend(self) -> Any:
        if self._backend is None:
            self._backend = self._backend_loader()
        return self._backend

    def is_ready(self, source: str, target: str) -> bool:
        """Check whether the requested Argos language pair is installed locally."""
        try:
            backend = self._get_backend()
            installed = backend.get_installed_languages()
            src_lang = next((l for l in installed if l.code == source), None)
            dst_lang = next((l for l in installed if l.code == target), None)
            if not src_lang or not dst_lang:
                return False
            return src_lang.get_translation(dst_lang) is not None
        except Exception:
            return False

    def _translate_uncached(self, text: str, source: str, target: str) -> str:
        backend = self._get_backend()
        if not self.is_ready(source, target):
            raise RuntimeError(
                f"Chưa cài model dịch offline Argos ({source} → {target}). "
                "Hãy chạy `python setup_models.py` khi có mạng một lần đầu."
            )
        return str(backend.translate(text, source, target))
