"""Bahçedeki sabit kameranın karelerini sunucuya yollar (yalnızca Python ve OpenCV gerekir).

  python tools/kamera_gonder.py --ad TUZAK-1 --saat 6                    takılı kameradan 6 saatte bir kare
  python tools/kamera_gonder.py --ad TUZAK-1 --klasor D:/kareler         klasöre yeni düşen fotoğraflar
  python tools/kamera_gonder.py --ad TUZAK-1 --bir                       tek kare gönder ve çık (deneme)

Sunucuda KOKARCA_KAMERA_ANAHTARI ayarlandıysa aynı ortam değişkeni bu bilgisayarda da tanımlı olmalı.
"""
import argparse
import json
import os
import time
import urllib.request
import uuid
from pathlib import Path


def send(server: str, name: str, jpeg: bytes, hours: float) -> dict:
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="hours"\r\n\r\n{hours}\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="kare.jpg"\r\nContent-Type: image/jpeg\r\n\r\n').encode() \
        + jpeg + f"\r\n--{b}--\r\n".encode()
    h = {"Content-Type": f"multipart/form-data; boundary={b}"}
    if os.environ.get("KOKARCA_KAMERA_ANAHTARI"):
        h["X-Kamera"] = os.environ["KOKARCA_KAMERA_ANAHTARI"]
    with urllib.request.urlopen(urllib.request.Request(f"{server.rstrip('/')}/api/cameras/{name}/frame", body, h), timeout=30) as r:
        return json.loads(r.read())


def grab(index: int) -> bytes:
    import cv2
    cam = cv2.VideoCapture(index)
    try:
        for _ in range(15):  # ışık ayarı otursun
            ok, im = cam.read()
        if not ok:
            raise RuntimeError("kameradan görüntü alınamadı")
        return cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()
    finally:
        cam.release()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ad", required=True)
    p.add_argument("--sunucu", default="http://127.0.0.1:8000")
    p.add_argument("--saat", type=float, default=6)
    p.add_argument("--kamera", type=int, default=0)
    p.add_argument("--klasor", type=Path)
    p.add_argument("--bir", action="store_true")
    a = p.parse_args()
    seen = set() if a.bir else {f.name for f in a.klasor.glob("*.jp*g")} if a.klasor else set()
    while True:
        try:
            if a.klasor:
                new = sorted((f for f in a.klasor.glob("*.jp*g") if f.name not in seen), key=lambda f: f.stat().st_mtime)
                for f in new[-1:] if a.bir else new:
                    print(f.name, send(a.sunucu, a.ad, f.read_bytes(), a.saat))
                    seen.add(f.name)
            else:
                print(time.strftime("%d.%m %H:%M"), send(a.sunucu, a.ad, grab(a.kamera), a.saat))
        except Exception as e:  # ağ ya da kamera kesintisinde betik durmasın
            print("gönderilemedi:", e)
        if a.bir:
            break
        time.sleep(60 if a.klasor else a.saat * 3600)


if __name__ == "__main__":
    main()
