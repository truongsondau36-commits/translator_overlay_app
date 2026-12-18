@echo off
setlocal

echo ============================================
echo   Screen Translator Overlay - Build .exe
echo ============================================
echo.
echo [1/3] Cai dat thu vien...
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo LOI: cai dat thu vien that bai. Kiem tra ket noi mang / pip.
    pause
    exit /b 1
)

echo.
echo [2/3] Don dep ban build cu (neu co)...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del /q ScreenTranslatorOverlay.spec 2>nul

echo.
echo [3/3] Dong goi file .exe bang PyInstaller...
echo.
echo LUU Y: Neu ban DA dat thu muc "tesseract\" (chua tesseract.exe + tessdata)
echo canh file main.py de dong goi Tesseract vao luon trong exe, script se
echo tu dong gom thu muc do vao ban build.
echo.

if exist "tesseract\tesseract.exe" (
    pyinstaller --noconfirm --onefile --windowed ^
        --name "ScreenTranslatorOverlay" ^
        --add-data "tesseract;tesseract" ^
        main.py
) else (
    echo (Khong thay thu muc tesseract\ -> se KHONG dong goi Tesseract kem theo.
    echo  Nguoi dung se can tu cai Tesseract-OCR rieng, xem README.md.)
    pyinstaller --noconfirm --onefile --windowed ^
        --name "ScreenTranslatorOverlay" ^
        main.py
)

echo.
echo ============================================
echo Hoan tat! File .exe nam trong: dist\ScreenTranslatorOverlay.exe
echo ============================================
pause
