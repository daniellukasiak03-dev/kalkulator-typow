# Uruchamia aplikację i otwiera ją w przeglądarce. Zatrzymanie: Ctrl+C.
param([switch]$BezPrzegladarki)
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONIOENCODING = "utf-8"
if (-not (Test-Path ".venv")) { & "$PSScriptRoot\instaluj.ps1" }
$port = 8000
$linia = Select-String -Path config.toml -Pattern '^\s*port\s*=\s*(\d+)' | Select-Object -First 1
if ($linia) { $port = [int]$linia.Matches[0].Groups[1].Value }
if (-not $BezPrzegladarki) {
    Start-Job -ArgumentList $port -ScriptBlock { param($p) Start-Sleep -Seconds 3; Start-Process "http://localhost:$p" } | Out-Null
}
& .\.venv\Scripts\python.exe -m aplikacja.serwer
