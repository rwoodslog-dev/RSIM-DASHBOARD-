@echo off
rem Fabrique RSIM-Setup.exe sur le Bureau : installateur RSIM pour un ami (dashs SimHub inclus, sans tes donnees perso)
cd /d "%~dp0"
where python >NUL 2>&1
if errorlevel 1 (
  echo Python introuvable : installe Python 3 depuis python.org en cochant "Add python.exe to PATH"
  pause
  exit /b
)
if not exist RSIM.exe (
  echo RSIM.exe absent : lance d abord build_exe.bat
  pause
  exit /b
)
python -m pip install --upgrade pyinstaller >NUL
python tools\make_setup.py
rmdir /s /q build_setup >nul 2>&1
pause
