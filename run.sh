#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[1/4] Tạo môi trường ảo Python (.venv)..."
  python3 -m venv .venv
fi

source .venv/bin/activate

if [ ! -f ".venv/.installed" ]; then
  echo "[2/4] Cài đặt thư viện (PyQt6 + PaddleOCR + VietOCR + Argos Translate)..."
  python -m pip install --upgrade pip
  pip install -r requirements.txt
  echo ok > .venv/.installed
fi

if [ ! -f ".venv/.models_ready" ]; then
  echo "[3/4] Tải model dịch offline Argos EN <-> VI (chỉ chạy 1 lần đầu)..."
  python setup_models.py
  echo ok > .venv/.models_ready
fi

echo "[4/4] Khởi động ScreenTranslate..."
python main.py
