# Dodaje codzienne odświeżanie do Harmonogramu zadań Windows (domyślnie 07:30).
param([string]$Godzina = "07:30")
$skrypt = Join-Path $PSScriptRoot "odswiez.ps1"
$akcja = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$skrypt`""
$wyzwalacz = New-ScheduledTaskTrigger -Daily -At $Godzina
Register-ScheduledTask -TaskName "Kalkulator typow - odswiezanie" -Action $akcja -Trigger $wyzwalacz -Force | Out-Null
Write-Host "Zadanie dodane: codziennie o $Godzina. Usuniesz je w Harmonogramie zadań (nazwa: Kalkulator typow - odswiezanie)."
