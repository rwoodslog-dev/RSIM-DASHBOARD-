@echo off
rem Fabrique RSIM Notes.exe (copilote AC Rally : notes du pack, ta voix, overlay aux styles RSIM)
cd /d "%~dp0"
where python >NUL 2>&1
if errorlevel 1 (
  echo Python introuvable : installe Python 3 depuis python.org en cochant "Add python.exe to PATH"
  pause
  exit /b
)
python -m pip install --upgrade pyinstaller pywebview
echo Fabrication de RSIM Notes.exe (1 min)...
python -m PyInstaller --noconfirm --onefile --windowed --name "RSIM Notes" --icon rsim.ico ^
  --hidden-import webview.platforms.edgechromium --collect-all webview --hidden-import wave --hidden-import hashlib ^
  --hidden-import unicodedata --hidden-import base64 --hidden-import queue ^
  rsim_notes.py
if not exist "dist\RSIM Notes.exe" (
  echo ECHEC : regarde les messages au-dessus
  pause
  exit /b
)
taskkill /f /im "RSIM Notes.exe" >nul 2>&1
timeout /t 1 /nobreak >nul
copy /y "dist\RSIM Notes.exe" "RSIM Notes.exe" >nul
rmdir /s /q build >nul 2>&1
del /q "RSIM Notes.spec" >nul 2>&1
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\RSIM Notes.lnk');$s.TargetPath='%~dp0RSIM Notes.exe';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0rsim.ico';$s.Save()"
echo.
echo Termine : RSIM Notes.exe + raccourci RSIM Notes sur le Bureau.
pause
