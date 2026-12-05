@echo off
rem  Build a standalone PersianCalendar.exe (no Python needed on the target PC)
setlocal
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --windowed --onedir --name PersianCalendar ^
  --add-data "assets;assets" ^
  --exclude-module tkinter ^
  --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick ^
  --exclude-module PySide6.QtQuickWidgets ^
  --exclude-module PySide6.QtWebEngineCore ^
  --exclude-module PySide6.QtWebEngineWidgets ^
  --exclude-module PySide6.QtMultimedia ^
  --exclude-module PySide6.QtPdf ^
  --exclude-module PySide6.QtCharts ^
  --exclude-module PySide6.QtDataVisualization ^
  --exclude-module PySide6.Qt3DCore ^
  --exclude-module PySide6.QtBluetooth ^
  --exclude-module PySide6.QtSql ^
  --exclude-module PySide6.QtTest ^
  main.py
if errorlevel 1 (
    echo BUILD FAILED
    pause
    exit /b 1
)
echo.
echo Done: dist\PersianCalendar\PersianCalendar.exe
pause
