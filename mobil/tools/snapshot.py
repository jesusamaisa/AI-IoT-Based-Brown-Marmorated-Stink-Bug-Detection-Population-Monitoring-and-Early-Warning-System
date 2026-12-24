"""Mobil uygulamanın ÇEVRİMDIŞI modu için ana projeden veri anlık görüntüsü alır.

Ana projenin FastAPI arka ucunu (sunucu başlatmadan, TestClient ile) çağırır ve sonuçları
public/offline/ altına JSON olarak yazar; şekilleri, örnek görselleri ve ONNX modellerini kopyalar.
Ana projede hiçbir dosyayı değiştirmez (yalnızca okur).

  python tools/snapshot.py            (mobil klasöründen; ana proje ../kokarca-tespit)
  python tools/snapshot.py --hizli    yalnızca model sonuçları, mevsim verisi ve ONNX modelleri
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import cv2
import numpy as np

MOBIL = Path(__file__).resolve().parents[1]
PROJ = MOBIL.parent / "kokarca-tespit"
OUT = MOBIL / "public" / "offline"
sys.path[:0] = [str(PROJ), str(PROJ / "src")]

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app  # noqa: E402
from kokarca.config import FIGURES, MODELS, cfg, class_tr, classes  # noqa: E402
from kokarca.dataset import IMAGES  # noqa: E402


def dump(name: str, obj) -> None:
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {name:28s} {p.stat().st_size / 1024:8.1f} KB")


def get(c: TestClient, url: str):
    r = c.get(url)
    r.raise_for_status()
    return r.json()


def save_jpg(src: Path, dst: Path, max_w: int, q: int = 82) -> None:
    img = cv2.imread(str(src))
    if img.shape[1] > max_w:
        img = cv2.resize(img, (max_w, int(img.shape[0] * max_w / img.shape[1])), interpolation=cv2.INTER_AREA)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, q])


def fuzzy_grid() -> dict:
    """Bulanık risk sistemini bir ızgarada önceden hesaplar; uygulama üç doğrusal ara değerleme yapar."""
    from kokarca.risk import fuzzy_risk
    ax = {"new7": np.arange(0, 80.01, 2.0), "gen": np.round(np.arange(0, 3.001, 0.1), 2),
          "t": np.arange(0, 35.01, 1.0)}
    vals = np.zeros((len(ax["new7"]), len(ax["gen"]), len(ax["t"])), np.float32)
    t0 = time.time()
    for i, a in enumerate(ax["new7"]):
        for j, b in enumerate(ax["gen"]):
            for k, c in enumerate(ax["t"]):
                vals[i, j, k] = fuzzy_risk(float(a), float(b), float(c))
        print(f"\r  bulanık ızgara {i + 1}/{len(ax['new7'])}  ({time.time() - t0:.0f} s)", end="")
    print()
    return {"axes": {k: v.tolist() for k, v in ax.items()}, "values": np.round(vals, 2).ravel().tolist()}


def copy_models() -> None:
    lapse = PROJ / "outputs" / "timelapse"  # python -m kokarca.timelapse
    if lapse.exists():
        shutil.copytree(lapse, OUT / "timelapse", dirs_exist_ok=True)
    print("[snapshot] cihaz modelleri")
    mdir = MOBIL / "public" / "models"
    mdir.mkdir(parents=True, exist_ok=True)
    for name in ("tuzak2_yolo11s_640.onnx", "yolo11n_all_640.onnx", "agac_yolo11n_640.onnx", "agac_yolo11n_416.onnx", "agac_yolo11n_320.onnx"):
        if not (MODELS / name).exists():
            print(f"  models/{name} yok, atlandı")
            continue
        shutil.copy2(MODELS / name, mdir / name)
        print(f"  models/{name}  {(mdir / name).stat().st_size / 1e6:.1f} MB")


def main() -> None:
    if "--hizli" in sys.argv:
        dump("results.json", get(TestClient(app), "/api/results"))
        dump("season.json", get(TestClient(app), "/api/season"))
        return copy_models()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    c = TestClient(app)
    print("[snapshot] API yanıtları")
    a = cfg()["alert"]
    dump("meta.json", {"classes": [{"id": k, "tr": class_tr(k)} for k in classes()], "alert": a,
                       "created": time.strftime("%Y-%m-%d %H:%M")})

    first = get(c, "/api/traps")
    by_date = {d: get(c, f"/api/traps?date={d}")["traps"] for d in first["dates"]}
    dump("traps.json", {"latest": first["date"], "dates": first["dates"], "by_date": by_date})
    for t in cfg()["simulation"]["traps"]:
        dump(f"series/{t['id']}.json", get(c, f"/api/traps/{t['id']}/series"))
    for name, url in [("gbif.json", "/api/gbif"), ("region.json", "/api/region"), ("results.json", "/api/results"),
                      ("labeling.json", "/api/labeling"), ("reports.json", "/api/reports"), ("season.json", "/api/season")]:
        dump(name, get(c, url))

    print("[snapshot] örnek görseller")
    samples = get(c, "/api/samples")
    for s in samples:
        src = IMAGES / f"{s['id']}.jpg"
        save_jpg(src, OUT / "samples" / f"{s['id']}.jpg", 1600)
        save_jpg(src, OUT / "samples" / f"{s['id']}_t.jpg", 320, 78)
        s["url"] = f"offline/samples/{s['id']}_t.jpg"
    dump("samples.json", samples)

    print("[snapshot] şekiller")
    (OUT / "figures").mkdir()
    for p in FIGURES.glob("*"):
        if p.suffix in (".png", ".jpg"):
            shutil.copy2(p, OUT / "figures" / p.name)

    print("[snapshot] bilgi tabanı")
    from kokarca.rag import load_chunks
    dump("kb.json", [{"title": k.title, "heading": k.heading, "text": k.text, "source": k.source} for k in load_chunks()])

    print("[snapshot] bulanık risk ızgarası")
    dump("fuzzy_grid.json", fuzzy_grid())

    copy_models()
    print("[snapshot] bitti ->", OUT)


if __name__ == "__main__":
    main()
