@echo off
rem Fabrique RSIM Dash.exe : UNE appli (dash du telephone + macros vocales + notes du copilote AC Rally)
cd /d "%~dp0"
where python >NUL 2>&1
if errorlevel 1 (
  echo Python introuvable : installe Python 3 depuis python.org en cochant "Add python.exe to PATH"
  pause
  exit /b
)
echo Installation des outils (1 seule fois)...
python -m pip install --upgrade pyinstaller pywebview
python -m pip install --upgrade vosk numpy pygame-ce
if not exist tools\vosk-model-small-fr-0.22 (
  echo Telechargement du modele vocal francais Vosk - 40 Mo, 1 seule fois...
  powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip -OutFile $env:TEMP\vosk-fr.zip; Expand-Archive -Force $env:TEMP\vosk-fr.zip tools"
)
echo Fabrication de RSIM Dash.exe (1-2 min)...
python -m PyInstaller --noconfirm --onefile --windowed --name "RSIM Dash" --icon rsc.ico ^
  --hidden-import webview.platforms.edgechromium --collect-all webview --collect-all vosk --collect-all pygame ^
  --hidden-import xml.etree.ElementTree --hidden-import configparser --hidden-import uuid --hidden-import wave ^
  --hidden-import csv --hidden-import datetime --hidden-import random --hidden-import hashlib --hidden-import base64 ^
  --hidden-import struct --hidden-import rsim_app --hidden-import realnotes --hidden-import countdown --hidden-import unicodedata --hidden-import http.client --hidden-import queue --hidden-import statistics ^
  --hidden-import html --hidden-import mimetypes --hidden-import tempfile --hidden-import platform --hidden-import winreg --hidden-import zipfile ^
  rsim_dash.py
if not exist "dist\RSIM Dash.exe" (
  echo ECHEC : regarde les messages au-dessus
  pause
  exit /b
)
rem RSIM encore lance (fenetre fermee mais agent actif) : on l'arrete pour pouvoir remplacer RSIM.exe
taskkill /f /im "RSIM Dash.exe" >nul 2>&1
timeout /t 1 /nobreak >nul
copy /y "dist\RSIM Dash.exe" "RSIM Dash.exe" >nul
if errorlevel 1 echo ATTENTION : RSIM Dash.exe n'a pas pu etre remplace (ferme RSIM puis relance ce fichier)
rmdir /s /q build >nul 2>&1
del /q "RSIM Dash.spec" >nul 2>&1
echo Raccourci sur le Bureau...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\RSC Dashboard.lnk');$s.TargetPath='%~dp0RSIM Dash.exe';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0rsc.ico';$s.Save()"
echo.
echo Termine : RSIM Dash.exe + raccourci RSC Dashboard sur le Bureau.
pause
