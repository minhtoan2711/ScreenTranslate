#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[1/3] Tạo môi trường ảo Python (.venv)..."
  python3 -m venv .venv
fi

source .venv/bin/activate

if [ ! -f ".venv/.installed_onnx" ]; then
  echo "[2/3] Cài đặt bản siêu nhẹ (PyQt6 + RapidOCR ONNX + requests)..."
  python -m pip install --upgrade pip
  pip install -r requirements.txt
  echo ok > .venv/.installed_onnx
fi

echo "[3/3] Khởi động ScreenTranslate..."
python main.py
