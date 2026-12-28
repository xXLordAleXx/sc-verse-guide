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
echo.
echo Criando ambiente limpo de build (.venv_build)...
if not exist .venv_build %PY% -m venv .venv_build
if errorlevel 1 goto erro
set "BPY=.venv_build\Scripts\python.exe"
%BPY% -m pip install -q --upgrade pip
%BPY% -m pip install -q -r requirements.txt pyinstaller
if errorlevel 1 goto erro
set "COMUM=--noconfirm --onefile --icon build_exe\ponte.ico --add-data ponte_sc\web;ponte_sc\web --exclude-module pkg_resources --exclude-module setuptools --paths ."
echo.
echo Gerando SCVerseGuide.exe (app)...
%BPY% -m PyInstaller %COMUM% --console --name SCVerseGuide --hidden-import psutil --hidden-import segno --hidden-import ponte_sc.gamelog --hidden-import ponte_sc.refino --hidden-import ponte_sc.ocr --hidden-import ponte_sc.teclado --hidden-import ponte_sc.lojas --hidden-import ponte_sc.comercio --hidden-import ponte_sc.jogadores --hidden-import ponte_sc.catalogo --hidden-import ponte_sc.noticias --hidden-import PIL.ImageOps --hidden-import PIL.ImageChops --hidden-import zstandard --hidden-import mss --collect-submodules winrt --collect-all vosk --collect-all _sounddevice_data --hidden-import sounddevice build_exe\entrada_painel.py
if errorlevel 1 goto erro
echo.
echo Gerando PonteSC-acao.exe (comandos para stream deck, sem janela)...
%BPY% -m PyInstaller %COMUM% --windowed --name PonteSC-acao --hidden-import psutil --hidden-import ponte_sc.teclado --hidden-import zstandard build_exe\entrada_acao.py
if errorlevel 1 goto erro
if not exist distribuir mkdir distribuir
copy /y dist\SCVerseGuide.exe distribuir\ >nul
copy /y dist\PonteSC-acao.exe distribuir\ >nul
copy /y LEIA-ME-EXE.txt distribuir\ >nul
if /i "%~1"=="semparar" exit /b 0
echo.
echo Pronto! Para compartilhar, envie o conteudo da pasta "distribuir":
echo   SCVerseGuide.exe, PonteSC-acao.exe e LEIA-ME-EXE.txt
explorer distribuir
pause
exit /b 0
:erro
echo.
echo Falhou. Mande um print desta janela.
if /i not "%~1"=="semparar" pause
exit /b 1
