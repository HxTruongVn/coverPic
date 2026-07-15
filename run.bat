@echo off
chcp 65001 > nul

:: Kiểm tra nhanh trước khi chạy
python -c "import numpy, cv2, PIL, customtkinter" > nul 2>&1
if errorlevel 1 (
    echo [!] Chua cai du thu vien. Chay setup.bat truoc.
    pause
    exit /b 1
)

:: Chạy app
python pipeline_app.py
if errorlevel 1 (
    echo.
    echo [LOI] App bi loi. Xem thong bao phia tren.
    pause
)
