@echo off
chcp 65001 >NUL
rem RSC Dashboard : met l'appli a sa place et cree le raccourci du Bureau avec le logo RSC
cd /d "%~dp0"
echo.
echo  === RSC Dashboard : installation du raccourci ===
echo.
if exist "dist\RSIM Dash.exe" (
  taskkill /f /im "RSIM Dash.exe" >nul 2>&1
  timeout /t 1 /nobreak >nul
  copy /y "dist\RSIM Dash.exe" "RSIM Dash.exe" >nul
  if errorlevel 1 echo  ATTENTION : RSIM Dash.exe n'a pas pu etre copie : ferme l'appli puis relance ce fichier.
)
if not exist "RSIM Dash.exe" (
  echo  ! RSIM Dash.exe introuvable : lance d'abord build_dash.bat
  pause
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$w=New-Object -ComObject WScript.Shell; $d=[Environment]::GetFolderPath('Desktop');" ^
  "Get-ChildItem $d -Filter 'RSIM Dash*.lnk' | Remove-Item -ErrorAction SilentlyContinue;" ^
  "$s=$w.CreateShortcut($d+'\RSC Dashboard.lnk'); $s.TargetPath='%~dp0RSIM Dash.exe'; $s.WorkingDirectory='%~dp0';" ^
  "$s.IconLocation='%~dp0rsc.ico,0'; $s.Description='RSC Dashboard (RallySimCrew)'; $s.Save()"
ie4uinit.exe -show
echo  OK : raccourci "RSC Dashboard" sur le Bureau (si l'icone ne change pas : F5 sur le Bureau).
echo.
pause
