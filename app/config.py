"""Configuration management for ScreenTranslate."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple

DEFAULT_CONFIG_DIR = Path.home() / ".screentranslate"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.json"

VALID_DIRECTIONS = ("en-vi", "vi-en")
VALID_DISPLAY_MODES = ("overlay", "popup")
VALID_OCR_BACKENDS = ("embedded", "readinvoice_server")
VALID_TRANSLATOR_BACKENDS = ("online", "argos_offline")


@dataclass
class AppConfig:
    """User-configurable settings persisted to JSON."""

    direction: str = "en-vi"
    display_mode: str = "popup"
    ocr_backend: str = "embedded"
    translator_backend: str = "online"
    readinvoice_server_url: str = "http://127.0.0.1:8765"
    hotkey_snip: str = "<ctrl>+<shift>+q"
    hotkey_quick_translate: str = "<ctrl>+<shift>+d"
    hotkey_swap: str = "<ctrl>+<shift>+s"
    saved_region: Optional[List[int]] = None  # [left, top, width, height]
    show_floating_toolbar: bool = True
    merge_paragraphs: bool = True
    upscale_min_width: int = 0
    keep_on_top: bool = True
    cache_size: int = 512

    def normalized(self) -> "AppConfig":
        """Clamp invalid values back to safe defaults."""
        if self.direction not in VALID_DIRECTIONS:
            self.direction = "en-vi"
        if self.display_mode not in VALID_DISPLAY_MODES:
            self.display_mode = "popup"
        if self.ocr_backend not in VALID_OCR_BACKENDS:
            self.ocr_backend = "embedded"
        if self.translator_backend not in VALID_TRANSLATOR_BACKENDS:
            self.translator_backend = "online"
        if not isinstance(self.upscale_min_width, int) or self.upscale_min_width < 0:
            self.upscale_min_width = 0
        if not isinstance(self.cache_size, int) or self.cache_size < 16:
            self.cache_size = 512
        self.hotkey_snip = (self.hotkey_snip or "<ctrl>+<shift>+q").strip()
        self.hotkey_quick_translate = (
            self.hotkey_quick_translate or "<ctrl>+<shift>+d"
        ).strip()
        self.hotkey_swap = (self.hotkey_swap or "<ctrl>+<shift>+s").strip()
        self.readinvoice_server_url = (
            self.readinvoice_server_url or "http://127.0.0.1:8765"
        ).rstrip("/")

        if self.saved_region is not None:
            if (
                isinstance(self.saved_region, (list, tuple))
                and len(self.saved_region) == 4
                and all(isinstance(v, (int, float)) for v in self.saved_region)
            ):
                left, top, width, height = (int(v) for v in self.saved_region)
                if width >= 8 and height >= 8:
                    self.saved_region = [left, top, width, height]
                else:
                    self.saved_region = None
            else:
                self.saved_region = None
        return self

    def saved_region_tuple(self) -> Optional[Tuple[int, int, int, int]]:
        if self.saved_region and len(self.saved_region) == 4:
            return (
                int(self.saved_region[0]),
                int(self.saved_region[1]),
                int(self.saved_region[2]),
                int(self.saved_region[3]),
            )
        return None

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
