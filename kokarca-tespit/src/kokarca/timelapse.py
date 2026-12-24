"""Zaman atlamalı görüntü ve tuzak bakım ölçüleri.

  python -m kokarca.timelapse   -> outputs/timelapse/{000..}.jpg + liste.json, outputs/trapcare.json

Gündüz tuzak kareleri çekim sırasıyla, eşit aralıklı seçilir. Tarihler benzetimdir (dataset.add_simulated_field_info).
Bakım ölçüsü: kutuların kapladığı alan / görüntü alanı, parlaklık, kontrast ve netlik; bütün tuzak karelerinin dağılımı yazılır.
"""
from __future__ import annotations

import json

import cv2
import numpy as np

from .config import DATA, OUTPUTS
from .dataset import IMAGES, load_inventory

N = 48


def _read(i: str):
    p = next(IMAGES.glob(f"{i}.*"))
    return cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)


def _boxes(i: str) -> np.ndarray:
    p = DATA / "labels" / f"{i}.txt"
    return np.loadtxt(p, ndmin=2) if p.exists() and p.stat().st_size else np.zeros((0, 5))


def cover(b: np.ndarray) -> float:
    """Kutuların birleşik alanı (üst üste binenler bir kez), görüntü alanına oran."""
    m = np.zeros((300, 400), bool)
    for _, x, y, w, h in b[:, :5]:
        m[int(max(0, y - h / 2) * 300):int((y + h / 2) * 300) + 1, int(max(0, x - w / 2) * 400):int((x + w / 2) * 400) + 1] = True
    return float(m.mean())


def run() -> None:
    d = load_inventory()
    d = d[d.kind == "trap"].sort_values(["condition", "seq"])
    rows = []
    for r in d.itertuples():
        g = cv2.cvtColor(_read(r.image_id), cv2.COLOR_BGR2GRAY)
        k = 640 / max(g.shape)
        g = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        rows.append((r.condition, cover(_boxes(r.image_id)), g.mean(), g.std(), cv2.Laplacian(g, cv2.CV_64F).var()))
    a = np.array([x[1:] for x in rows], float)
    res = {"kare": len(rows)}
    for j, n in enumerate(("alan", "parlaklik", "kontrast", "netlik")):
        res[n] = {f"p{q}": round(float(np.percentile(a[:, j], q)), 3) for q in (0, 5, 50, 90, 95, 100)}
    (OUTPUTS / "trapcare.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))

    out = OUTPUTS / "timelapse"
    out.mkdir(exist_ok=True)
    day = d[d.condition == "day"].reset_index(drop=True)
    frames = []
    for n, j in enumerate(np.linspace(0, len(day) - 1, min(N, len(day))).round().astype(int)):
        r = day.iloc[j]
        im, b = _read(r.image_id), _boxes(r.image_id)
        k = 560 / im.shape[1]
        cv2.imencode(".jpg", cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 72])[1].tofile(str(out / f"{n:03d}.jpg"))
        frames.append({"n": n, "date": str(r.timestamp)[:10], "halys": int((b[:, 0] == 0).sum())})
    (out / "liste.json").write_text(json.dumps({"id": "ORD-01", "simulated_dates": True, "frames": frames}, ensure_ascii=False), encoding="utf-8")
    print(len(frames), "kare", sum(f.stat().st_size for f in out.glob("*.jpg")) // 1024, "KB")


if __name__ == "__main__":
    run()
