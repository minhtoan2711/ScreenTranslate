"""Unit tests for app.config."""

from app.config import AppConfig, load_config, save_config


def test_config_roundtrip(tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg = AppConfig(
        direction="vi-en",
        display_mode="popup",
        ocr_backend="readinvoice_server",
        readinvoice_server_url="http://127.0.0.1:8765/",
    )
    save_config(cfg, cfg_file)
    loaded = load_config(cfg_file)
    assert loaded.direction == "vi-en"
    assert loaded.display_mode == "popup"
    assert loaded.ocr_backend == "readinvoice_server"
    assert loaded.readinvoice_server_url == "http://127.0.0.1:8765"
    assert loaded.lang_pair() == ("vi", "en")
    assert loaded.direction_label() == "VI → EN"


def test_config_corrupted_file_falls_back_to_defaults(tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text("{not valid json", encoding="utf-8")
    loaded = load_config(cfg_file)
    assert loaded == AppConfig()


def test_config_normalizes_invalid_values(tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text(
        '{"direction": "jp-en", "display_mode": "unknown", "cache_size": 2}',
        encoding="utf-8",
    )
    loaded = load_config(cfg_file)
    assert loaded.direction == "en-vi"
    assert loaded.display_mode == "overlay"
    assert loaded.cache_size == 512


def test_swap_direction():
    cfg = AppConfig()
    assert cfg.swap_direction() == "vi-en"
    assert cfg.swap_direction() == "en-vi"
