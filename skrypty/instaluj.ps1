# Pierwsza instalacja: środowisko Pythona i zależności.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path ".venv")) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
& .\.venv\Scripts\python.exe -m pip install --quiet -r requirements.txt
Write-Host "Gotowe. Dane pobierzesz poleceniem: .\skrypty\odswiez.ps1"
