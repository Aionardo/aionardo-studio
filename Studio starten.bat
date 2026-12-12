@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

where py >nul 2>nul
if %errorlevel%==0 (
  set "PY_CMD=py -3"
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set "PY_CMD=python"
  ) else (
    where python3 >nul 2>nul
    if %errorlevel%==0 (
      set "PY_CMD=python3"
    ) else (
      echo.
      echo [FEHLER] Python 3 wurde nicht gefunden.
      echo Bitte lade Python herunter und setze unten im Installer den Haken bei "Add python.exe to PATH":
      echo https://www.python.org/downloads/
      start "" "https://www.python.org/downloads/"
      pause
      exit /b 1
    )
  )
)

if exist ".venv\Scripts\python.exe" (
  set "RUN_PY=.venv\Scripts\python.exe"
) else (
  set "RUN_PY=%PY_CMD%"
)

%RUN_PY% -c "import numpy, PIL, scipy, imageio_ffmpeg" >nul 2>nul
if not %errorlevel%==0 (
  echo.
  echo === Erster Start auf Windows: Richte Studio automatisch ein ^(dauert nur ca. 30 Sekunden^) ===
  %PY_CMD% setup.py --no-demo
  if not %errorlevel%==0 (
    echo.
    echo Einrichtung fehlgeschlagen. Bitte Fehlermeldung oben pruefen.
    pause
    exit /b 1
  )
)

if exist ".venv\Scripts\python.exe" (
  set "RUN_PY=.venv\Scripts\python.exe"
)

echo.
echo AIonardo Studio wird gestartet...
%RUN_PY% studio.py app
if not %errorlevel%==0 pause
