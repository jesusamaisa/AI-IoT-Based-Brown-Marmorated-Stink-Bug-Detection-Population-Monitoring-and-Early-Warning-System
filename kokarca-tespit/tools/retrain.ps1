# Elle etiketler içe aktarıldıktan sonra tüm hattı yeniden çalıştırır.
# Kullanım:  powershell -ExecutionPolicy Bypass -File tools\retrain.ps1 [-Quick]
#   -Quick : yalnız YOLO11s'i yeniden eğitir (yaklaşık 20 dk), tam karşılaştırma yerine
param([switch]$Quick)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = Join-Path $root "src"
Set-Location $root
python -m kokarca.labelstudio status
python -m kokarca.yolo_data
Push-Location (Join-Path $root "tools\weights")
if ($Quick) { python -m kokarca.train one --model yolo11s.pt --data all; python -m kokarca.train evaluate } else { python -m kokarca.train all }
Pop-Location
python -m kokarca.classifier all
python -m kokarca.timeseries
python -m kokarca.risk
python -m kokarca.region
python -m kokarca.analysis all
python -m kokarca.rag eval
python -m kokarca.report
Write-Host "Bitti. Rapor: outputs\Kokarca_Tespit_Raporu.docx  Sunum: outputs\Kokarca_Tespit_Sunum.pptx"
