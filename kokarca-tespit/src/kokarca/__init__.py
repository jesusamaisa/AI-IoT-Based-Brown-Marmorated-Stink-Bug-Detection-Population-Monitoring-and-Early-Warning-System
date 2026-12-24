"""Fındık bahçelerinde kokarca tespiti, sayımı ve erken uyarı sistemi."""
__version__ = "0.1.0"

import os as _os
# Ultralytics eksik paketleri genel Python ortamına kendiliğinden kurmaya çalışır (ör. onnxruntime-gpu).
# Bu, çalışan ortamı bozabildiği için kapatılır; eksik paket varsa hata verir, kurmaz.
_os.environ.setdefault("YOLO_AUTOINSTALL", "false")


def _load_dotenv() -> None:
    """Proje kökündeki .env dosyasını (ör. ANTHROPIC_API_KEY=...) ortama yükler.
    Zaten tanımlı değişkenlere dokunmaz; boş değerleri atlar. .env git'e gönderilmez (.gitignore)."""
    from pathlib import Path
    env = Path(__file__).resolve().parents[2] / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key and val:
            _os.environ.setdefault(key, val)


_load_dotenv()
