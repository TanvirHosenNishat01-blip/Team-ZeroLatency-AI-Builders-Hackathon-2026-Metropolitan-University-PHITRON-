$ErrorActionPreference = "Stop"
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not (Test-Path "$Root\datasets")) { New-Item -ItemType Directory -Path "$Root\datasets" | Out-Null }
$Out = Join-Path $Root "datasets\creditcard.csv"
Invoke-WebRequest -Uri "https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv" -OutFile $Out
$Hash = (Get-FileHash -Algorithm SHA256 $Out).Hash.ToLower()
$Expected = "76274b691b16a6c49d3f159c883398e03ccd6d1ee12d9d8ee38f4b4b98551a89"
if ($Hash -ne $Expected) { throw "SHA-256 mismatch: $Hash" }
Write-Output "OK $Hash"
