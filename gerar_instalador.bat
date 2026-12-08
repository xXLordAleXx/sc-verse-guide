@echo off
setlocal
cd /d "%~dp0"
echo === 1/2  Gerando SCVerseGuide.exe e PonteSC-acao.exe ===
call gerar_exe.bat semparar
if errorlevel 1 goto erro
echo.
echo === 2/2  Gerando o instalador (Inno Setup) ===
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo Inno Setup nao encontrado. Instalando pelo winget ^(gratuito, so na primeira vez^)...
  winget install -e --id JRSoftware.InnoSetup --accept-source-agreements --accept-package-agreements
  if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)
if not defined ISCC (
  echo Nao consegui instalar o Inno Setup. Baixe em https://jrsoftware.org/isdl.php e rode este arquivo de novo.
  goto erro
)
"%ISCC%" /Q instalador\SCVerseGuide.iss
if errorlevel 1 goto erro
echo.
echo Pronto! O instalador esta em:  distribuir\SCVerseGuide-Setup.exe
echo E so mandar esse arquivo. Quem receber da dois cliques e clica em Instalar.
explorer distribuir
pause
exit /b 0
:erro
echo.
echo Falhou. Mande um print desta janela.
pause
exit /b 1
