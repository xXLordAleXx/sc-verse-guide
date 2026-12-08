@echo off
setlocal
cd /d "%~dp0"
set "PY="
rem 1) lancador "py" (instalador do python.org / Python Install Manager)
py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
rem 2) "python" no PATH (ignora o atalho falso da Microsoft Store)
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY python3 -c "import sys" >nul 2>&1 && set "PY=python3"
rem 3) pastas comuns de instalacao
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*" "%LOCALAPPDATA%\Python\pythoncore-3*") do if exist "%%~D\python.exe" set "PY="%%~D\python.exe""
if not defined PY (
  echo Python nao encontrado. Abra o Prompt de Comando e digite:  py --version
  echo Se nao funcionar, reinstale o Python marcando "Add python.exe to PATH".
  pause
  exit /b 1
)
echo Usando: %PY%
title SC Verse Guide
%PY% -m pip install -q --disable-pip-version-check --no-warn-script-location -r requirements.txt
%PY% -m ponte_sc
pause
