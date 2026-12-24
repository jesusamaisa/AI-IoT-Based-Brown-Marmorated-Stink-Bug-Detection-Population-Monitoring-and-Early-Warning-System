# Label Studio'yu proje verisiyle başlatır: http://localhost:8080
# Kullanım (proje kökünden):  powershell -ExecutionPolicy Bypass -File tools\label_studio.ps1
$root = Split-Path -Parent $PSScriptRoot
$env:LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED = "true"
$env:LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT = Join-Path $root "data"
$env:LABEL_STUDIO_BASE_DATA_DIR = Join-Path $root "tools\ls-data"
$ls = Join-Path $root "tools\ls-venv\Scripts\label-studio.exe"
if (-not (Test-Path $ls)) {
    Write-Host "Label Studio sanal ortamı yok, kuruluyor (bir kez, birkaç dakika)..."
    python -m venv (Join-Path $root "tools\ls-venv")
    & (Join-Path $root "tools\ls-venv\Scripts\python.exe") -m pip install "label-studio" "sentry-sdk>=2,<3"
}
Write-Host "Yerel dosya kökü: $env:LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT"
Write-Host "Local Storage yolu olarak şunu girin: $(Join-Path $root 'data\images')"
& $ls start --port 8080
