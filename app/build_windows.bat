@echo off
REM Build GhaithToolsSuite.exe on Windows
python -m pip install --upgrade pyinstaller
if exist assets\logo.ico (
  python -m PyInstaller --onefile --windowed --name GhaithToolsSuite --icon assets\logo.ico --add-data "assets;assets" main.py
) else (
  python -m PyInstaller --onefile --windowed --name GhaithToolsSuite main.py
)
echo.
echo Done: dist\GhaithToolsSuite.exe
pause
