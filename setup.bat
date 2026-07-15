@echo off
chcp 65001 > nul
echo.
echo ============================================================
echo   PHOTO MASTER PRO – Cài đặt tự động
echo ============================================================
echo.

:: Kiểm tra Python
python --version > nul 2>&1
if errorlevel 1 (
    echo [LOI] Chua cai Python! Tai tai: https://www.python.org/downloads/
    echo       Nho tick "Add Python to PATH" khi cai.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PY_VER=%%v
echo [OK] Python %PY_VER%

:: Kiểm tra pip
pip --version > nul 2>&1
if errorlevel 1 (
    echo [LOI] pip khong hoat dong. Thu: python -m ensurepip
    pause
    exit /b 1
)

echo.
echo [1/6] Cai numpy...
pip install "numpy==1.26.4" --quiet --user
echo      Xong.

echo [2/6] Cai Pillow, opencv, customtkinter...
pip install "pillow>=10.0" opencv-python customtkinter --quiet --user
echo      Xong.

echo [3/6] Cai mediapipe...
pip install "mediapipe==0.10.14" --quiet --user
echo      Xong.

echo [4/6] Cai torch + torchvision (tuong thich GFPGAN)...
pip install torch==2.0.1 torchvision==0.15.2 --quiet --user
echo      Xong.

echo [5/6] Cai GFPGAN + Real-ESRGAN...
pip install gfpgan realesrgan basicsr facexlib --quiet --user
echo      Xong.

echo [6/6] Cai rembg...
pip install rembg --quiet --user
echo      Xong.

echo.
echo [Kiem tra] Thu import cac thu vien chinh...
python -c "import numpy, cv2, PIL, mediapipe, torch, gfpgan, rembg, customtkinter; print('[OK] Tat ca thu vien san sang!')"
if errorlevel 1 (
    echo [CANH BAO] Co the con thieu mot so thu vien, xem log phia tren.
)

echo.
echo ============================================================
echo   Hoan tat! Chay chuong trinh bang:
echo      python pipeline_app.py
echo ============================================================
echo.
pause
