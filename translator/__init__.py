"""Offline translation package for ScreenTranslate."""

from translator.argos_engine import ArgosTranslator
from translator.base import TranslatorBase, should_skip_translation

__all__ = ["ArgosTranslator", "TranslatorBase", "should_skip_translation"]
