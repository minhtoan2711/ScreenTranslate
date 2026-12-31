"""One-time setup script to download offline Argos Translate EN <-> VI packages.

Run once with an internet connection:
    python setup_models.py
After completion, ScreenTranslate translates 100% offline.
"""

from __future__ import annotations

import sys

PAIRS = [("en", "vi"), ("vi", "en")]


def install_pairs() -> int:
    try:
        import argostranslate.package as pkg
        import argostranslate.translate as tr
    except ImportError:
        print(
            "[ERROR] Chưa cài argostranslate. Hãy chạy: pip install -r requirements.txt"
        )
        return 1

    print("[1/3] Đang cập nhật danh mục gói ngôn ngữ Argos...")
    pkg.update_package_index()
    available = pkg.get_available_packages()
    installed_langs = {l.code: l for l in tr.get_installed_languages()}

    for src, dst in PAIRS:
        src_lang = installed_langs.get(src)
        dst_lang = installed_langs.get(dst)
        if src_lang and dst_lang and src_lang.get_translation(dst_lang) is not None:
            print(f"  ✓ Gói {src} → {dst} đã được cài sẵn.")
            continue

        match = next(
            (p for p in available if p.from_code == src and p.to_code == dst),
            None,
        )
        if match is None:
            print(f"  ✗ Không tìm thấy gói {src} → {dst} trên Argos index.")
            continue

        print(f"[2/3] Đang tải và cài gói {src} → {dst}...")
        download_path = match.download()
        pkg.install_from_path(download_path)
        print(f"  ✓ Đã cài xong gói {src} → {dst}.")

    print("[3/3] Hoàn tất! ScreenTranslate đã sẵn sàng chạy offline 100%.")
    return 0


if __name__ == "__main__":
    sys.exit(install_pairs())
