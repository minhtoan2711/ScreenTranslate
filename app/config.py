"""Configuration management for ScreenTranslate."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Tuple

DEFAULT_CONFIG_DIR = Path.home() / ".screentranslate"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.json"

VALID_DIRECTIONS = ("en-vi", "vi-en")
VALID_DISPLAY_MODES = ("overlay", "popup")
VALID_OCR_BACKENDS = ("embedded", "readinvoice_server")


@dataclass
class AppConfig:
    """User-configurable settings persisted to JSON."""

    direction: str = "en-vi"
    display_mode: str = "overlay"
    ocr_backend: str = "embedded"
    readinvoice_server_url: str = "http://127.0.0.1:8765"
    hotkey_snip: str = "<ctrl>+<shift>+q"
    hotkey_swap: str = "<ctrl>+<shift>+s"
    upscale_min_width: int = 1400
    keep_on_top: bool = True
    cache_size: int = 512

    def normalized(self) -> "AppConfig":
        """Clamp invalid values back to safe defaults."""
        if self.direction not in VALID_DIRECTIONS:
            self.direction = "en-vi"
        if self.display_mode not in VALID_DISPLAY_MODES:
            self.display_mode = "overlay"
        if self.ocr_backend not in VALID_OCR_BACKENDS:
            self.ocr_backend = "embedded"
        if not isinstance(self.upscale_min_width, int) or self.upscale_min_width < 0:
            self.upscale_min_width = 1400
        if not isinstance(self.cache_size, int) or self.cache_size < 16:
            self.cache_size = 512
        self.readinvoice_server_url = (
            self.readinvoice_server_url or "http://127.0.0.1:8765"
        ).rstrip("/")
        return self

    def lang_pair(self) -> Tuple[str, str]:
        """Return (source_lang, target_lang) for the current direction."""
        src, dst = self.direction.split("-", 1)
        return src, dst

    def swap_direction(self) -> str:
        """Toggle translation direction between EN->VI and VI->EN."""
        self.direction = "vi-en" if self.direction == "en-vi" else "en-vi"
        return self.direction

    def direction_label(self) -> str:
        """Human-readable label for UI badges and tray items."""
        return "EN → VI" if self.direction == "en-vi" else "VI → EN"


def load_config(path: Path | None = None) -> AppConfig:
    """Load config from JSON, returning defaults if missing or corrupted."""
    cfg_path = path or DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        return AppConfig()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppConfig()
    except (OSError, json.JSONDecodeError):
        return AppConfig()

    allowed = set(AppConfig.__dataclass_fields__.keys())
    filtered = {k: v for k, v in raw.items() if k in allowed}
    return AppConfig(**filtered).normalized()


def save_config(cfg: AppConfig, path: Path | None = None) -> Path:
    """Persist config atomically to JSON."""
    cfg_path = path or DEFAULT_CONFIG_PATH
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg.normalized()
    tmp_path = cfg_path.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(asdict(cfg), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp_path.replace(cfg_path)
    return cfg_path
