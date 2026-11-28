$ErrorActionPreference = "Stop"
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$env:PYTHONPATH = "$Root\backend;$Root\ml"
& "$Root\.venv\Scripts\python.exe" -m fraudpulse.train
Write-Output "Retraining replaces artifacts\model.ubj and the published numbers."
