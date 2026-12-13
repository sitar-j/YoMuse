@echo off
rem Build YoMuse.exe with PyInstaller (run inside the venv).
pip install pyinstaller pillow
pyinstaller --noconfirm --onefile --windowed --name YoMuse --collect-all PySide6 ^
  --icon icon.ico --noupx ^
  --add-data "dictionary.default.json;." ^
  --add-data "lines.default.json;." ^
  --add-data "icon.png;." ^
  app.py
echo.
echo Built: dist\YoMuse.exe
echo Put YoMuse.exe next to the extension folder and image folder to distribute.
pause
