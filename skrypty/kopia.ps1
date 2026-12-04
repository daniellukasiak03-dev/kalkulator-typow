# Kopia bazy do dane\kopie\ z datą w nazwie.
Set-Location (Split-Path $PSScriptRoot -Parent)
& .\.venv\Scripts\python.exe -m dane.kopia
