"""Çekim kalitesi uyarısının (bulanık, karanlık, uzak) eşiklerini ölçer.

Eşikler doğrulama bölümünden seçilir, test bölümünde ölçülür. Ölçütler arayüzdeki quality.ts ile aynıdır:
  netlik    : uzun kenar 640 piksele indirilmiş gri görüntüde Laplace varyansı
  parlaklık : aynı görüntünün ortalaması (0-255)
  boyut     : kutunun kenarı (alanın karekökü) / görüntünün uzun kenarı
python -m kokarca.quality -> outputs/quality_results.json
"""
from __future__ import annotations

import json

import cv2
import numpy as np
import pandas as pd

if __package__ in (None, ""):
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, MODELS, OUTPUTS

TREE, CONF, N = DATA / "tree", 0.45, 150


def gray640(img):
    k = 640 / max(img.shape[:2])
    s = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
    return cv2.cvtColor(s, cv2.COLOR_BGR2GRAY)


def sharpness(img) -> float:
    return float(cv2.Laplacian(gray640(img), cv2.CV_64F).var())


def brightness(img) -> float:
    return float(gray640(img).mean())


def norm(img):
    k = 640 / max(img.shape[:2])
    return cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)


def shrink(img, f):
    h, w = img.shape[:2]
    s = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    out = np.full_like(img, 114)
    y, x = (h - s.shape[0]) // 2, (w - s.shape[1]) // 2
    out[y:y + s.shape[0], x:x + s.shape[1]] = s
    return out, (x, y, f)


def load(split):
    m = pd.read_csv(TREE / "manifest.csv")
    m = m[(m.split == split) & (m.boxes > 0) & m["class"].isin(["halyomorpha_halys", "palomena_prasina", "nezara_viridula"])]
    m = m.sample(min(N, len(m)), random_state=0)
    for f in m.file:
        p = next(iter((TREE / "images").rglob(f)), None)
        lab = next(iter((TREE / "labels").rglob(f.rsplit(".", 1)[0] + ".txt")), None)
        if p is None or lab is None:
            continue
        img = norm(cv2.imread(str(p)))
        h, w = img.shape[:2]
        b = np.loadtxt(lab, ndmin=2)
        b = b[b[:, 0] < 3] if len(b) else b
        if len(b):
            yield img, np.c_[(b[:, 1] - b[:, 3] / 2) * w, (b[:, 2] - b[:, 4] / 2) * h, (b[:, 1] + b[:, 3] / 2) * w, (b[:, 2] + b[:, 4] / 2) * h]


def hits(pred, gt):
    if not len(pred):
        return np.zeros(len(gt), bool)
    x1, y1 = np.maximum(gt[:, None, :2], pred[None, :, :2]).transpose(2, 0, 1)
    x2, y2 = np.minimum(gt[:, None, 2:], pred[None, :, 2:]).transpose(2, 0, 1)
    i = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    a = lambda b: (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return (i / (a(gt)[:, None] + a(pred)[None] - i)).max(1) >= 0.5


def variants(img, gt):
    yield "normal", 0, img, gt
    for s in (1, 2, 3, 4, 6):
        yield "bulanık", s, cv2.GaussianBlur(img, (0, 0), s), gt
    for k in (0.5, 0.3, 0.2, 0.1):
        yield "karanlık", k, (img * k).astype(np.uint8), gt
    for f in (0.7, 0.5, 0.35, 0.25, 0.15):
        im, (x, y, k) = shrink(img, f)
        yield "uzak", f, im, gt * k + np.array([x, y, x, y])


def run() -> dict:
    from ultralytics import YOLO
    model, rows = YOLO(str(MODELS / "agac_yolo11s.pt")), []
    for split in ("val", "test"):
        for k, (img, gt) in enumerate(load(split)):
            vs = list(variants(img, gt))
            for (kind, lv, im, g), r in zip(vs, model.predict([v[2] for v in vs], conf=CONF, imgsz=640, verbose=False)):
                for h, b in zip(hits(r.boxes.xyxy.cpu().numpy(), g), g):
                    rows.append(dict(split=split, img=k, kind=kind, level=lv, sharp=sharpness(im), bright=brightness(im), hit=bool(h),
                                     size=float(np.sqrt((b[2] - b[0]) * (b[3] - b[1])) / max(im.shape[:2]))))
    d = pd.DataFrame(rows)
    d.to_csv(OUTPUTS / "quality_rows.csv", index=False)
    return d


# Doğrulama bölümünden seçildi: normal fotoğrafların en az %98'i bu sınırların üstünde
SHARP_MIN, BRIGHT_MIN, SIZE_MIN = 8.0, 30.0, 0.08


def summary(d: pd.DataFrame) -> dict:
    """Seçilen eşiklerin test bölümündeki yanlış uyarı ve yakalama oranı."""
    t = d[d.split == "test"]
    im = t.groupby(["kind", "level", "img"]).agg(sharp=("sharp", "first"), bright=("bright", "first"), hit=("hit", "mean")).reset_index()
    im["warn"] = (im.sharp < SHARP_MIN) | (im.bright < BRIGHT_MIN)
    lv = im.groupby(["kind", "level"]).agg(n=("hit", "size"), recall=("hit", "mean"), warned=("warn", "mean")).reset_index()
    s = t[t.kind.isin(["normal", "uzak"])]
    cut = pd.cut(s["size"], [0, .03, .05, .08, .12, .2, 1])
    size = [{"from": float(k.left), "to": float(k.right), "n": int(len(g)), "recall": round(float(g.hit.mean()), 3)} for k, g in s.groupby(cut, observed=True)]
    from .dataset import IMAGES, load_inventory
    inv = load_inventory()
    tr = [cv2.imread(str(IMAGES / f"{i}.jpg")) for i in inv[inv.kind == "trap"].image_id.iloc[::4]]
    trap = [(sharpness(x), brightness(x)) for x in tr]
    return {"thresholds": {"sharp": SHARP_MIN, "bright": BRIGHT_MIN, "size": SIZE_MIN}, "levels": lv.round(3).to_dict("records"), "size": size,
            "trap": {"n": len(trap), "warned": sum(a < SHARP_MIN or b < BRIGHT_MIN for a, b in trap),
                     "sharp_min": round(min(a for a, _ in trap), 1), "bright_min": round(min(b for _, b in trap), 1)}}


if __name__ == "__main__":
    import sys
    rows = OUTPUTS / "quality_rows.csv"
    out = summary(pd.read_csv(rows) if "--ozet" in sys.argv and rows.exists() else run())
    (OUTPUTS / "quality_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(pd.DataFrame(out["levels"]).to_string(), out["size"], out["trap"], sep="\n")
