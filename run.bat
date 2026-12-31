@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv" (
    echo [1/3] Dang tao moi truong ao Python .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo Loi: khong tim thay Python. Hay cai Python 3.10 va tick Add Python to PATH.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

if not exist ".venv\.installed_onnx" (
    echo [2/3] Dang cai dat ban sieu nhe - PyQt6, RapidOCR ONNX, requests...
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    if errorlevel 1 (
        echo Loi cai dat thu vien. Hay kiem tra ket noi mang va Python 3.9-3.11.
        pause
        exit /b 1
    )
    echo ok > .venv\.installed_onnx
)

echo [3/3] Dang khoi dong ScreenTranslate...
python main.py
pause
