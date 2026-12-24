# Web uygulamasını başlatır: http://localhost:8000
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path "frontend\dist")) { npm --prefix frontend install; npm --prefix frontend run build }
python -m uvicorn backend.app:app --port 8000
