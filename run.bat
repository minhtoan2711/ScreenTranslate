@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv" (
    echo [1/4] Dang tao moi truong ao Python .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo Loi: khong tim thay Python. Hay cai Python 3.10 va tick Add Python to PATH.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

if not exist ".venv\.installed" (
    echo [2/4] Dang cai dat thu vien - PyQt6, PaddleOCR, VietOCR, Argos Translate...
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    if errorlevel 1 (
        echo Loi cai dat thu vien. Hay kiem tra ket noi mang va Python 3.9-3.11.
        pause
        exit /b 1
    )
    echo ok > .venv\.installed
)

if not exist ".venv\.models_ready" (
    echo [3/4] Dang tai model dich offline Argos EN-VI va VI-EN - chi 1 lan dau...
    python setup_models.py
    if errorlevel 1 (
        echo Loi tai model Argos. Hay kiem tra ket noi mang.
        pause
        exit /b 1
    )
    echo ok > .venv\.models_ready
)

echo [4/4] Dang khoi dong ScreenTranslate...
python main.py
pause
