"""Tuzak modellerinin gözle düzeltilmiş test etiketlerine göre ölçümü.

  python -m kokarca.review            -> outputs/review_results.json

Neden ayrı?  `train evaluate` otomatik ön-etiketlere göre ölçer. O etiketlerde mandal, feromon kapsülü, sinek ve
yaprak da kokarca sayıldığı için çıkan skor modelin ön-etiketle uyumudur. Buradaki ölçüm, 79 tuzak test karesinde
gözle düzeltilmiş kokarca kutularını kullanır (data/labels_reviewed/trap_test.json). Eğitim etiketleri değişmez.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, MODELS, OUTPUTS, cfg
from .dataset import IMAGES

REVIEWED = DATA / "labels_reviewed" / "trap_test.json"
MATCH_IOU = 0.3  # sayım için yeterli örtüşme: ön-etiket kutuları bacakları da içerir, düzeltilmişler gövdeyi sarar


def _overlap(a, b) -> tuple[float, float]:
    """(IoU, a'nın b içinde kalan oranı)"""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0, 0.0
    inter = w * h
    aa, ab = (a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])
    return inter / (aa + ab - inter), inter / aa


def score(truth: dict, preds: dict, conf: float = 0.25, iou_thr: float = MATCH_IOU) -> dict:
    """truth: {kare: {kokarca, emin_degil}}, preds: {kare: [[x1,y1,x2,y2,güven], ...]}"""
    rec, counts, n, tp, fp = [], [], 0, 0, 0
    for iid, t in truth.items():
        used, c = set(), 0
        n += len(t["kokarca"])
        for p in sorted(preds.get(iid, []), key=lambda p: -p[4]):
            best, k = max(((_overlap(p, g)[0], k) for k, g in enumerate(t["kokarca"]) if k not in used), default=(0, -1))
            if best >= iou_thr:
                used.add(k)
                ok = 1
            elif any(_overlap(p, g)[1] > 0.5 for g in t["emin_degil"]):
                continue
            else:
                ok = 0
            rec.append((p[4], ok))
            if p[4] >= conf:
                c, tp, fp = c + 1, tp + ok, fp + 1 - ok
        counts.append((len(t["kokarca"]), c))
    rec.sort(key=lambda r: -r[0])
    hits = np.cumsum([r[1] for r in rec]) if rec else np.array([0])
    prec, recall = hits / np.arange(1, len(hits) + 1), hits / max(1, n)
    ap = float(np.mean([max(prec[recall >= q], default=0) for q in np.linspace(0, 1, 101)]))
    a = np.array(counts)
    return {"boxes": n, "AP": round(ap, 3), "precision": round(tp / max(1, tp + fp), 3), "recall": round(tp / max(1, n), 3),
            "true_per_frame": round(float(a[:, 0].mean()), 1), "counted_per_frame": round(float(a[:, 1].mean()), 1),
            "count_mae": round(float(np.abs(a[:, 0] - a[:, 1]).mean()), 2)}


def _auto_labels(ids) -> dict:
    out = {}
    for iid in ids:
        p = DATA / "labels" / f"{iid}.txt"
        rows = [list(map(float, l.split())) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
        out[iid] = [[(r[1] - r[3] / 2) * 1600, (r[2] - r[4] / 2) * 1200, (r[1] + r[3] / 2) * 1600,
                     (r[2] + r[4] / 2) * 1200, 1.0] for r in rows if r[0] == 0]
    return out


def run() -> dict:
    from ultralytics import RTDETR, YOLO
    truth = json.loads(REVIEWED.read_text(encoding="utf-8"))["kareler"]
    parts = {"all": truth, "day": {k: v for k, v in truth.items() if "_day_" in k},
             "night": {k: v for k, v in truth.items() if "_night_" in k}}
    res = {"match_iou": MATCH_IOU, "frames": len(truth), "models": {},
           "auto_labels": {k: score(t, _auto_labels(t)) for k, t in parts.items()}}
    for mp in sorted(MODELS.glob("*_all.pt")):
        meta = json.loads(mp.with_suffix(".json").read_text()) if mp.with_suffix(".json").exists() else {}
        m = RTDETR(str(mp)) if meta.get("kind") == "RTDETR" else YOLO(str(mp))
        preds = {}
        for iid in truth:
            b = m.predict(str(IMAGES / f"{iid}.jpg"), imgsz=meta.get("imgsz", 1024), conf=0.05, iou=0.5, max_det=1000,
                          verbose=False, device=cfg()["training"]["device"])[0].boxes
            preds[iid] = [[*x, c] for x, c, k in zip(b.xyxy.tolist(), b.conf.tolist(), b.cls.tolist()) if int(k) == 0]
        res["models"][mp.stem] = {k: score(t, preds) for k, t in parts.items()}
        print(f"[düzeltilmiş test] {mp.stem:14s}", res["models"][mp.stem]["all"])
    print("[düzeltilmiş test] otomatik etiket", res["auto_labels"]["all"])
    (OUTPUTS / "review_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    run()
