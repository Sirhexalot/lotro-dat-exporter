@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>nul
cd /d "%~dp0"
title LOTRO data export

echo ============================================================
echo   LOTRO data export
echo ============================================================
echo.

rem --- find Python ---------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python was not found.
    echo.
    echo Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during the installation.
    echo Then close this window and start start.bat again.
    echo.
    pause
    exit /b 1
)
for /f "delims=" %%v in ('%PY% -c "import sys;print(sys.version.split()[0])"') do set "PYVER=%%v"
echo Python found: !PYVER!
echo.

rem --- client folder -------------------------------------------------
set "CLIENT="
if exist "client.txt" (
    for /f "usebackq delims=" %%p in ("client.txt") do set "CLIENT=%%p"
)
if defined CLIENT if not exist "!CLIENT!\client_gamelogic.dat" set "CLIENT="

if not defined CLIENT (
    for %%P in (
        "C:\Program Files (x86)\StandingStoneGames\The Lord of the Rings Online"
        "C:\Program Files\StandingStoneGames\The Lord of the Rings Online"
        "C:\Program Files (x86)\Steam\steamapps\common\The Lord of the Rings Online"
        "C:\Program Files\Steam\steamapps\common\The Lord of the Rings Online"
        "D:\Program Files (x86)\StandingStoneGames\The Lord of the Rings Online"
        "D:\Steam\steamapps\common\The Lord of the Rings Online"
    ) do (
        if not defined CLIENT if exist "%%~P\client_gamelogic.dat" set "CLIENT=%%~P"
    )
)

rem The example path holds parentheses, and an unquoted ")" inside an if block
rem ends the block early and fails with an error that says nothing.
set "BEISPIEL=C:\Program Files (x86)\StandingStoneGames\The Lord of the Rings Online"
if not defined CLIENT (
    echo The LOTRO folder was not found.
    echo Enter the folder that contains client_gamelogic.dat.
    echo Example: !BEISPIEL!
    echo.
    set /p "CLIENT=Folder: "
    set "CLIENT=!CLIENT:"=!"
    if not exist "!CLIENT!\client_gamelogic.dat" (
        echo.
        echo There is no client_gamelogic.dat in that folder. Stopping.
        pause
        exit /b 1
    )
    echo !CLIENT! > "client.txt"
    echo Folder saved to client.txt
)
echo LOTRO folder: !CLIENT!
echo.

rem --- languages -----------------------------------------------------
echo Languages: de = German, en = English, fr = French
set "LANGS="
set /p "LANGS=Which languages? [Enter = de en fr]: "
if not defined LANGS set "LANGS=de en fr"

rem --- target folder -------------------------------------------------
for /f "delims=" %%d in ('%PY% -c "import datetime;print(datetime.date.today())"') do set "TODAY=%%d"
set "OUT=out\export-!TODAY!"
if exist "!OUT!" set "OUT=out\export-!TODAY!-!RANDOM!"

echo.
echo This takes one to three minutes and about 3 GB of disk space.
echo.
%PY% exporters\export_sources.py --client "!CLIENT!" --discover --languages !LANGS! --output "!OUT!"
if errorlevel 1 (
    echo.
    echo The export failed. The reason is above.
    echo Common causes: a language file is missing in the LOTRO folder,
    echo not enough disk space, or the client is downloading an update.
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   Done
echo ============================================================
echo.
echo The export is in:
echo   %CD%\!OUT!
echo.
echo It contains quests.json, deeds.json, areas.json, landmarks.json,
echo locations.json and raw.jsonl.
echo.
start "" "%CD%\!OUT!"
pause
