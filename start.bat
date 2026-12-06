@echo off
rem Lance RSIM dans UNE seule fenetre (pas de CMD qui reste ouvert)
cd /d "%~dp0"
rem "start.bat demo" = mode demo (donnees factices, console visible)
if /i "%~1"=="demo" (
  python server.py --demo
  pause
  exit /b
)
if exist RSIM.exe (
  start "" RSIM.exe %*
  exit /b
)
where pythonw >NUL 2>&1
if errorlevel 1 (
  echo Python introuvable : installe Python 3 depuis python.org en cochant "Add python.exe to PATH"
  pause
  exit /b
)
python -c "import webview" >NUL 2>&1
if errorlevel 1 (
  echo Premiere fois : installation de la fenetre RSIM...
  python -m pip install --quiet pywebview
)
python -c "import pygame" >NUL 2>&1
if errorlevel 1 python -m pip install --quiet pygame-ce
start "" pythonw rsim_app.py %*
exit /b
