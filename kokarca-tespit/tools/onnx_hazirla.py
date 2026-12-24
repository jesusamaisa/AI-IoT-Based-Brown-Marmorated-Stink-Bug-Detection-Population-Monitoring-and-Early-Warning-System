"""Android uygulamasının kullandığı ONNX modellerini .pt ağırlıklarından üretir ve mobil/public/models altına kopyalar.

  python tools/onnx_hazirla.py      (kokarca-tespit klasöründen)
"""
import shutil
from pathlib import Path

from ultralytics import YOLO

KOK = Path(__file__).resolve().parents[1]
MODELS, MOBIL = KOK / "models", KOK.parent / "mobil" / "public" / "models"
LISTE = [("tuzak2_yolo11s", 640), ("yolo11n_all", 640), ("agac_yolo11n", 640), ("agac_yolo11n", 416), ("agac_yolo11n", 320)]

if __name__ == "__main__":
    MOBIL.mkdir(parents=True, exist_ok=True)
    for ad, boy in LISTE:
        hedef = MODELS / f"{ad}_{boy}.onnx"
        if not hedef.exists():
            cikti = YOLO(str(MODELS / f"{ad}.pt")).export(format="onnx", imgsz=boy, simplify=True, dynamic=False, opset=17, device="cpu")
            shutil.move(cikti, hedef)
        shutil.copy2(hedef, MOBIL / hedef.name)
        print(hedef.name, f"{hedef.stat().st_size / 1e6:.1f} MB")
