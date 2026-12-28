
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
$exe = "$PWD\dist\SCVerseGuide.exe"; mkdir C:\b\LIVE\Bin64, C:\c\LIVE\Bin64 | Out-Null
Set-Content C:\b\LIVE\Bin64\StarCitizen.exe ('x'*1000)
[IO.File]::WriteAllBytes('C:\c\LIVE\Bin64\StarCitizen.exe', [byte[]]((,[byte]0*64)+[Convert]::FromBase64String('CiJzYy9nYW1lL3RlbGVtZXRyeS92MS9zZXJ2aWNlLnByb3RvEhRzYy5nYW1lLnRlbGVtZXRyeS52MSIFCgNSZXEiBgoEUmVzcDJiChRHYW1lVGVsZW1ldHJ5U2VydmljZRJKCg9UZWxlbWV0cnlTdHJlYW0SGS5zYy5nYW1lLnRlbGVtZXRyeS52MS5SZXEaGi5zYy5nYW1lLnRlbGVtZXRyeS52MS5SZXNwMAFiBnByb3RvMw==')+(,[byte]255*64)))
$falhas = 0
foreach ($c in @(@('sem jogo','',8811,$true),@('sem telemetria','--exe C:\b\LIVE\Bin64\StarCitizen.exe',8812,$true),@('ok','--exe C:\c\LIVE\Bin64\StarCitizen.exe',8813,$false))) {
  "##### $($c[0])"; Remove-Item "$env:LOCALAPPDATA\PonteSC\config.json" -EA SilentlyContinue
  $q = Start-Process $exe "$($c[1]) --sem-navegador --porta $($c[2])" -RedirectStandardOutput C:\o.txt -RedirectStandardError C:\e.txt -PassThru -WindowStyle Hidden
  Start-Sleep 14
  try { $h=(Invoke-WebRequest "http://127.0.0.1:$($c[2])/" -UseBasicParsing).StatusCode
    $t=(Get-Content "$env:LOCALAPPDATA\PonteSC\config.json" -Raw|ConvertFrom-Json).token
    $e=Invoke-RestMethod "http://127.0.0.1:$($c[2])/api/estado?t=$t"
    "http=$h aviso=$($e.info.aviso)"; if ([bool]$e.info.aviso -ne $c[3]) { $falhas++; 'AVISO ERRADO' } } catch { $falhas++; "FALHOU $_" }
  Get-Process SCVerseGuide -EA SilentlyContinue | Stop-Process -Force; Start-Sleep 1
  if ((Get-Content C:\o.txt,C:\e.txt -Raw) -match 'Traceback') { $falhas++; 'TRACEBACK' }; Get-Content C:\e.txt
}
"falhas: $falhas"; exit $falhas
