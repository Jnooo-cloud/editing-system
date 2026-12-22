@echo off
rem Startet einen Schritt des Pakets: pipeline\run.cmd <skript> ...
setlocal
set "HIER=%~dp0"
set "PY=%HIER%..\tools\python\venv\Scripts\python.exe"
if not exist "%PY%" (echo Python-Umgebung fehlt. Zuerst die Einrichtung ausfuehren: powershell -ExecutionPolicy Bypass -File pipeline\setup.ps1 & exit /b 2)
rem ohne Klammerblock: eine Klammer in den Argumenten beendete sonst den Block (auf Windows ungeprueft)
if exist "%HIER%run.pyc" goto pyc
"%PY%" "%HIER%run.py" %*
exit /b %ERRORLEVEL%
:pyc
"%PY%" "%HIER%run.pyc" %*
exit /b %ERRORLEVEL%
