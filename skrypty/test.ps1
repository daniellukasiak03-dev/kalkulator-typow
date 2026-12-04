# Testy modelu i pobierania oraz test na prawdziwych wynikach z raportem i tabelą czynników.
param([switch]$TylkoSzybkie)
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONIOENCODING = "utf-8"
& .\.venv\Scripts\python.exe -m pytest -q
if ($LASTEXITCODE -ne 0 -or $TylkoSzybkie) { exit $LASTEXITCODE }
& .\.venv\Scripts\python.exe -m sprawdzenie.test_kroczacy | Out-Null
& .\.venv\Scripts\python.exe -m sprawdzenie.czynniki | Out-Null
Write-Host "Raport: sprawdzenie\raport.md   Czynniki: sprawdzenie\czynniki.md"
