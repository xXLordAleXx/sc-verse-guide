$ErrorActionPreference = 'Continue'
function T($t) { Write-Host "`n##### $t" }
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Invoke-WebRequest https://github.com/xXLordAleXx/sc-verse-guide/releases/download/v2.6.1/SCVerseGuide-Setup.exe -OutFile C:\setup.exe
(Get-FileHash C:\setup.exe).Hash
# some com o Python do PATH e do registro
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
Get-ChildItem env: | ? Name -match 'python' | % { Remove-Item "env:$($_.Name)" }
foreach ($d in 'C:\hostedtoolcache\windows\Python','C:\Windows\py.exe') { if (Test-Path $d) { Rename-Item $d "$(Split-Path $d -Leaf).off" -EA Continue } }
Remove-Item HKLM:\SOFTWARE\Python, HKCU:\SOFTWARE\Python -Recurse -EA SilentlyContinue
"python visivel: $([bool](Get-Command python,py,python3 -EA SilentlyContinue))"

T 'INSTALAR'
$p = Start-Process C:\setup.exe '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS="desktopicon,atalhosdeck" /LOG=C:\inst.log' -Wait -PassThru
"codigo do instalador: $($p.ExitCode)"
$app = "$env:LOCALAPPDATA\Programs\SCVerseGuide"; Get-ChildItem $app | ft Name,Length
"atalhos: $((Get-ChildItem "$([Environment]::GetFolderPath('MyDocuments'))\PonteSC atalhos" -Recurse -File -EA SilentlyContinue).Count)"
$exe = "$app\SCVerseGuide.exe"
function Roda($a, $s = 25, $e = $exe) {
  '' | Set-Content C:\in.txt
  $q = Start-Process $e $a -RedirectStandardInput C:\in.txt -RedirectStandardOutput C:\o.txt -RedirectStandardError C:\e.txt -PassThru -WindowStyle Hidden
  $script:q = $q
  if ($q.WaitForExit($s * 1000)) { "saiu, codigo $($q.ExitCode)" } else { "continua aberto apos $s s" }
}
function Sai { Get-Content C:\o.txt, C:\e.txt -EA SilentlyContinue }

T 'A) PC SEM STAR CITIZEN'
Roda '--sem-navegador'; Sai
T 'B) STARCITIZEN.EXE SEM O SERVICO DE TELEMETRIA'
$b = 'C:\b\LIVE\Bin64'; mkdir $b -Force | Out-Null; Set-Content "$b\StarCitizen.exe" ('x' * 1000)
Roda "--exe $b\StarCitizen.exe --sem-navegador"; Sai
T 'C) JOGO COM O SERVICO'
$c = 'C:\c\LIVE\Bin64'; mkdir $c -Force | Out-Null
$fdp = [Convert]::FromBase64String('CiJzYy9nYW1lL3RlbGVtZXRyeS92MS9zZXJ2aWNlLnByb3RvEhRzYy5nYW1lLnRlbGVtZXRyeS52MSIFCgNSZXEiBgoEUmVzcDJiChRHYW1lVGVsZW1ldHJ5U2VydmljZRJKCg9UZWxlbWV0cnlTdHJlYW0SGS5zYy5nYW1lLnRlbGVtZXRyeS52MS5SZXEaGi5zYy5nYW1lLnRlbGVtZXRyeS52MS5SZXNwMAFiBnByb3RvMw==')
[IO.File]::WriteAllBytes("$c\StarCitizen.exe", [byte[]]((,[byte]0 * 64) + $fdp + (,[byte]255 * 64)))
Roda "--exe $c\StarCitizen.exe --canal LIVE --sem-navegador"
try { "pagina HTTP: $((Invoke-WebRequest http://127.0.0.1:8765/ -UseBasicParsing).StatusCode)" } catch { "HTTP: $_" }
"DLLs de runtime carregadas:"
Get-Process SCVerseGuide -EA SilentlyContinue | % { $_.Modules } | ? ModuleName -match 'python3|vcruntime|msvcp|ucrtbase' | select -Unique FileName | ft -HideTableHeaders
Get-Process SCVerseGuide -EA SilentlyContinue | Stop-Process -Force
Sai
T 'D) PASTA TEMP BLOQUEADA'
mkdir C:\semacesso -Force | Out-Null; icacls C:\semacesso /deny "$($env:USERNAME):(OI)(CI)(W)" | Out-Null
$t=$env:TEMP; $env:TEMP='C:\semacesso'; $env:TMP='C:\semacesso'
Roda '--sem-navegador' 15; Sai; $env:TEMP=$t; $env:TMP=$t
Get-Process SCVerseGuide -EA SilentlyContinue | Stop-Process -Force
T 'E) .BAT DO SOURCE CODE SEM PYTHON'
foreach ($x in 'iniciar.bat','configurar.bat','gerar_exe.bat') { "--- $x"; cmd /c "$PWD\$x < nul 2>&1" }
exit 0
