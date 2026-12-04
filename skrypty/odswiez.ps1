# Codzienne odświeżanie danych (także z Harmonogramu zadań). Wynik dopisywany do dane\odswiez.log.
param([string[]]$Zrodla = @())
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONIOENCODING = "utf-8"
"=== $(Get-Date -Format 'yyyy-MM-dd HH:mm') ===" | Out-File -Append -Encoding utf8 dane\odswiez.log
& .\.venv\Scripts\python.exe -m zrodla.odswiez @Zrodla | Tee-Object -Variable wynik
$wynik | Out-File -Append -Encoding utf8 dane\odswiez.log
exit $LASTEXITCODE
