@echo off
rem RSIM Dash : range tout ce qui ne sert plus (ancienne appli complete) dans _a_supprimer. Rien n'est efface.
cd /d "%~dp0"
tasklist | find /i "RSIM" >nul && (echo Ferme RSIM Dash avant de lancer ce rangement. & pause & exit /b)
if not exist _a_supprimer mkdir _a_supprimer
if not exist _a_supprimer\web mkdir _a_supprimer\web
if exist "rsim_notes.py" move /y "rsim_notes.py" "_a_supprimer\" >nul && echo   range : rsim_notes.py
if exist "rsim_notes.json" move /y "rsim_notes.json" "_a_supprimer\" >nul && echo   range : rsim_notes.json
if exist "rsim_notes.log" move /y "rsim_notes.log" "_a_supprimer\" >nul && echo   range : rsim_notes.log
if exist "coach.py" move /y "coach.py" "_a_supprimer\" >nul && echo   range : coach.py
if exist "coaching.py" move /y "coaching.py" "_a_supprimer\" >nul && echo   range : coaching.py
if exist "acserver.py" move /y "acserver.py" "_a_supprimer\" >nul && echo   range : acserver.py
if exist "radio.py" move /y "radio.py" "_a_supprimer\" >nul && echo   range : radio.py
if exist "moza.py" move /y "moza.py" "_a_supprimer\" >nul && echo   range : moza.py
if exist "rigs.py" move /y "rigs.py" "_a_supprimer\" >nul && echo   range : rigs.py
if exist "pithouse.py" move /y "pithouse.py" "_a_supprimer\" >nul && echo   range : pithouse.py
if exist "tts.py" move /y "tts.py" "_a_supprimer\" >nul && echo   range : tts.py
if exist "ffb.py" move /y "ffb.py" "_a_supprimer\" >nul && echo   range : ffb.py
if exist "build_exe.bat" move /y "build_exe.bat" "_a_supprimer\" >nul && echo   range : build_exe.bat
if exist "build_notes.bat" move /y "build_notes.bat" "_a_supprimer\" >nul && echo   range : build_notes.bat
if exist "RSIM.exe" move /y "RSIM.exe" "_a_supprimer\" >nul && echo   range : RSIM.exe
if exist "RSIM Notes.exe" move /y "RSIM Notes.exe" "_a_supprimer\" >nul && echo   range : RSIM Notes.exe
if exist "coaching.json" move /y "coaching.json" "_a_supprimer\" >nul && echo   range : coaching.json
if exist "coach" move /y "coach" "_a_supprimer\" >nul && echo   range : coach
if exist "acserver" move /y "acserver" "_a_supprimer\" >nul && echo   range : acserver
if exist "acserver.json" move /y "acserver.json" "_a_supprimer\" >nul && echo   range : acserver.json
if exist "radio.json" move /y "radio.json" "_a_supprimer\" >nul && echo   range : radio.json
if exist "radio_overlay.json" move /y "radio_overlay.json" "_a_supprimer\" >nul && echo   range : radio_overlay.json
if exist "rigs_profiles.json" move /y "rigs_profiles.json" "_a_supprimer\" >nul && echo   range : rigs_profiles.json
if exist "ffb_presets.json" move /y "ffb_presets.json" "_a_supprimer\" >nul && echo   range : ffb_presets.json
if exist "ffb_profiles.json" move /y "ffb_profiles.json" "_a_supprimer\" >nul && echo   range : ffb_profiles.json
if exist "ffb_state.json" move /y "ffb_state.json" "_a_supprimer\" >nul && echo   range : ffb_state.json
if exist "moza_sdk" move /y "moza_sdk" "_a_supprimer\" >nul && echo   range : moza_sdk
if exist "moza_worker.log" move /y "moza_worker.log" "_a_supprimer\" >nul && echo   range : moza_worker.log
if exist "ing_memoire.json" move /y "ing_memoire.json" "_a_supprimer\" >nul && echo   range : ing_memoire.json
if exist "course_overlay.json" move /y "course_overlay.json" "_a_supprimer\" >nul && echo   range : course_overlay.json
if exist "overlay.json" move /y "overlay.json" "_a_supprimer\" >nul && echo   range : overlay.json
if exist "entrainement.json" move /y "entrainement.json" "_a_supprimer\" >nul && echo   range : entrainement.json
if exist "entrainement_mesures.json" move /y "entrainement_mesures.json" "_a_supprimer\" >nul && echo   range : entrainement_mesures.json
if exist "web\ac.html" move /y "web\ac.html" "_a_supprimer\web\" >nul && echo   range : web\ac.html
if exist "web\acserver.html" move /y "web\acserver.html" "_a_supprimer\web\" >nul && echo   range : web\acserver.html
if exist "web\analyse.html" move /y "web\analyse.html" "_a_supprimer\web\" >nul && echo   range : web\analyse.html
if exist "web\coaching.html" move /y "web\coaching.html" "_a_supprimer\web\" >nul && echo   range : web\coaching.html
if exist "web\course.html" move /y "web\course.html" "_a_supprimer\web\" >nul && echo   range : web\course.html
if exist "web\entrainement.html" move /y "web\entrainement.html" "_a_supprimer\web\" >nul && echo   range : web\entrainement.html
if exist "web\ffb.html" move /y "web\ffb.html" "_a_supprimer\web\" >nul && echo   range : web\ffb.html
if exist "web\graphisme.html" move /y "web\graphisme.html" "_a_supprimer\web\" >nul && echo   range : web\graphisme.html
if exist "web\guide.html" move /y "web\guide.html" "_a_supprimer\web\" >nul && echo   range : web\guide.html
if exist "web\mode.html" move /y "web\mode.html" "_a_supprimer\web\" >nul && echo   range : web\mode.html
if exist "web\montage.html" move /y "web\montage.html" "_a_supprimer\web\" >nul && echo   range : web\montage.html
if exist "web\pacenotes.html" move /y "web\pacenotes.html" "_a_supprimer\web\" >nul && echo   range : web\pacenotes.html
if exist "web\photos.html" move /y "web\photos.html" "_a_supprimer\web\" >nul && echo   range : web\photos.html
if exist "web\radio.html" move /y "web\radio.html" "_a_supprimer\web\" >nul && echo   range : web\radio.html
if exist "web\studio.html" move /y "web\studio.html" "_a_supprimer\web\" >nul && echo   range : web\studio.html
if exist "web\telemetry.html" move /y "web\telemetry.html" "_a_supprimer\web\" >nul && echo   range : web\telemetry.html
if exist "web\volant.html" move /y "web\volant.html" "_a_supprimer\web\" >nul && echo   range : web\volant.html
if exist "web\overlay.html" move /y "web\overlay.html" "_a_supprimer\web\" >nul && echo   range : web\overlay.html
if exist "web\layers.js" move /y "web\layers.js" "_a_supprimer\web\" >nul && echo   range : web\layers.js
if exist "web\entrainement_programme.json" move /y "web\entrainement_programme.json" "_a_supprimer\web\" >nul && echo   range : web\entrainement_programme.json
echo.
echo Termine. Lance RSIM Dash pour verifier que tout marche, puis supprime le dossier _a_supprimer.
pause
