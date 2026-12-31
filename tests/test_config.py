"""Unit tests for simplified AppConfig (EN -> VI)."""

from app.config import AppConfig, load_config, save_config


def test_config_roundtrip(tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg = AppConfig(
        ocr_backend="rapidocr",
        translator_backend="google",
        readinvoice_server_url="http://127.0.0.1:8765/",
        hotkey_fixed="<ctrl>+<shift>+d",
        hotkey_reselect="<ctrl>+<shift>+s",
        hotkey_quick="<ctrl>+<shift>+q",
        saved_region=[100, 500, 800, 180],
        show_original_text=False,
    )
    save_config(cfg, cfg_file)
    loaded = load_config(cfg_file)
    assert loaded.direction == "en-vi"
    assert loaded.ocr_backend == "rapidocr"
    assert loaded.translator_backend == "google"
    assert loaded.readinvoice_server_url == "http://127.0.0.1:8765"
    assert loaded.saved_region_tuple() == (100, 500, 800, 180)
    assert loaded.show_original_text is False


def test_config_corrupted_file_falls_back_to_defaults(tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text("{not valid json", encoding="utf-8")
    loaded = load_config(cfg_file)
    assert loaded == AppConfig()


def test_config_normalizes_invalid_values(tmp_path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text(
        '{"direction": "vi-en", "ocr_backend": "invalid", "translator_backend": "bad", "cache_size": 2, "saved_region": [0, 0, 3, 3]}',
        encoding="utf-8",
    )
    loaded = load_config(cfg_file)
    assert loaded.direction == "en-vi"
    assert loaded.ocr_backend == "auto"
    assert loaded.translator_backend == "google"
    assert loaded.cache_size == 512
    assert loaded.saved_region is None
    assert loaded.saved_region_tuple() is None
