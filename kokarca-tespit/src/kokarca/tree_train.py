"""Ağaç modelinin eğitimi ve ölçümü. Tuzak modellerine dokunmaz; çıktı models/agac_yolo11s.pt olur.

  python -m kokarca.tree_train train [--epochs 60]
  python -m kokarca.tree_train train --name agac_yolo11n     # telefon için küçük model
  python -m kokarca.tree_train evaluate      # outputs/tree_results.json
  python -m kokarca.tree_train export        # models/agac_yolo11n_640.onnx
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import MODELS, OUTPUTS, ROOT, RUNS, YOLO, cfg
from .infer import KOKARCA
from .review import _overlap
from .tree_data import TREE, tree_classes

NAME = "agac_yolo11s"
IMGSZ = 640


def train(epochs: int = 60, batch: int = 16, name: str = NAME) -> Path:
    from ultralytics import YOLO as Y
    base = name.removeprefix("agac_") + ".pt"
    w = ROOT / "tools" / "weights" / base
    t0 = time.time()
    Y(str(w)).train(data=str(YOLO / "tree" / "data.yaml"), epochs=epochs, imgsz=IMGSZ, batch=batch, device=cfg()["training"]["device"],
                    workers=4, project=str(RUNS / "detect"), name=name, exist_ok=True, patience=15, seed=0, deterministic=False,
                    close_mosaic=10, amp=True, verbose=False,
                    # yakın çekimlerden uzaktaki küçük böceğe genelleme için geniş ölçek aralığı + mozaik
                    scale=0.8, degrees=15.0, fliplr=0.5, flipud=0.2, hsv_h=0.015, hsv_s=0.5, hsv_v=0.4, mosaic=1.0)
    shutil.copy2(RUNS / "detect" / name / "weights" / "best.pt", MODELS / f"{name}.pt")
    meta = {"name": name, "weights": base, "data": "tree", "epochs": epochs, "imgsz": IMGSZ, "batch": batch,
            "train_minutes": round((time.time() - t0) / 60, 1), "kind": "YOLO"}
    (MODELS / f"{name}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[ağaç] bitti", meta)
    return MODELS / f"{name}.pt"


def export(name: str = "agac_yolo11n") -> Path:
    """Telefon için ONNX (CPU). Kurulu paketlerle dışa aktarır, yeni paket kurmaz."""
    from ultralytics import YOLO as Y
    out = Y(str(MODELS / f"{name}.pt")).export(format="onnx", imgsz=IMGSZ, simplify=True, dynamic=False, opset=17, device="cpu")
    dst = MODELS / f"{name}_{IMGSZ}.onnx"
    shutil.move(out, dst)
    print("[ağaç] ONNX", dst, round(dst.stat().st_size / 1e6, 1), "MB")
    return dst


def _truth(split: str = "test") -> dict:
    """Gerçek kutular; sınıf kutu başına tutulur (bir fotoğrafta hem böcek hem yumurta kümesi olabilir)."""
    man, names = pd.read_csv(TREE / "manifest.csv"), tree_classes()
    out = {}
    for r in man[man.split == split].itertuples():
        rows = [list(map(float, l.split())) for l in (TREE / "labels" / f"{Path(r.file).stem}.txt").read_text().splitlines()]
        out[r.file] = {"source": r.source, "cls": [names[int(q[0])] for q in rows], "boxes": [[x - w / 2, y - h / 2, x + w / 2, y + h / 2] for _, x, y, w, h in rows]}
    return out


def _measure(truth: dict, preds: dict, conf: float, iou: float = 0.5) -> dict:
    """Kutu bulma (türden bağımsız), doğru tür ve 'kokarca mı' ölçümleri. Tahmin sınıfları model adlarıdır."""
    per = {c: [0, 0, 0] for c in tree_classes()}
    found = right = n = fp = tp_kok = kok_n = fp_kok = 0
    for f, t in truth.items():
        used, ps = set(), [p for p in sorted(preds.get(f, []), key=lambda p: -p[4]) if p[4] >= conf]
        n += len(t["boxes"])
        for c in t["cls"]:
            per[c][0] += 1
            kok_n += c in KOKARCA
        for p in ps:
            b, k = max(((_overlap(p, g)[0], k) for k, g in enumerate(t["boxes"]) if k not in used), default=(0, -1))
            c, g = p[5], t["cls"][k] if b >= iou else None
            if g is None:
                fp += 1
                fp_kok += c in KOKARCA
                continue
            used.add(k)
            found += 1
            per[g][1] += 1
            right += c == g
            per[g][2] += c == g
            tp_kok += c in KOKARCA and g in KOKARCA
            fp_kok += c in KOKARCA and g not in KOKARCA
    return {"photos": len(truth), "boxes": n, "recall_any": round(found / n, 3), "recall_species": round(right / n, 3),
            "precision_any": round(found / max(1, found + fp), 3), "kokarca_recall": round(tp_kok / max(1, kok_n), 3),
            "kokarca_precision": round(tp_kok / max(1, tp_kok + fp_kok), 3),
            "per_class": {c: {"n": v[0], "recall_any": round(v[1] / v[0], 3), "recall_species": round(v[2] / v[0], 3)}
                          for c, v in per.items() if v[0]}}


def _predict(path: Path, files, imgsz: int, shrink: float = 1.0) -> dict:
    import cv2
    from ultralytics import YOLO as Y
    m, out = Y(str(path)), {}
    for f in files:
        im = cv2.imdecode(np.fromfile(str(TREE / "images" / f), np.uint8), cv2.IMREAD_COLOR)
        if shrink != 1.0:  # uzaktan çekim benzetimi: fotoğraf küçültülüp gri tuvale konur
            h, w = im.shape[:2]
            s = cv2.resize(im, (int(w * shrink), int(h * shrink)), interpolation=cv2.INTER_AREA)
            im = np.full_like(im, 114)
            y0, x0 = (h - s.shape[0]) // 2, (w - s.shape[1]) // 2
            im[y0:y0 + s.shape[0], x0:x0 + s.shape[1]] = s
        h, w = im.shape[:2]
        b = m.predict(im, imgsz=imgsz, conf=0.05, iou=0.5, verbose=False, device=cfg()["training"]["device"])[0].boxes
        rows = []
        for x, c, k in zip(b.xyxy.tolist(), b.conf.tolist(), b.cls.tolist()):
            q = [x[0] / w, x[1] / h, x[2] / w, x[3] / h]
            if shrink != 1.0:
                q = [(v - (1 - shrink) / 2) / shrink for v in q]
            rows.append([*q, c, m.names[int(k)]])
        out[f] = rows
    return out


def evaluate(conf: float = 0.45) -> dict:
    from ultralytics import YOLO as Y
    every = _truth("test")
    truth = {f: t for f, t in every.items() if t["boxes"]}
    empty = [f for f, t in every.items() if not t["boxes"]]  # böceksiz yaprak parçaları
    res = {"conf": conf, "note": "Kutular GroundingDINO ile üretildi ve örnekleme ile gözden geçirildi; tür adı iNaturalist'ten.", "models": {}}
    for nm, path, size in ((NAME, MODELS / f"{NAME}.pt", IMGSZ), ("agac_yolo11n", MODELS / "agac_yolo11n.pt", IMGSZ), ("yolo11s_all", MODELS / "yolo11s_all.pt", 1024)):
        if not path.exists():
            continue
        pr = _predict(path, truth, size)
        c = conf if nm.startswith("agac") else 0.25  # tuzak modeli kendi uygulama eşiğiyle
        res["models"][nm] = _measure(truth, pr, c)
        pe = _predict(path, empty, size)
        res["models"][nm]["empty_photos"] = len(empty)
        res["models"][nm]["empty_with_false_alarm"] = sum(any(p[4] >= c for p in ps) for ps in pe.values())
        print(nm, json.dumps(res["models"][nm], ensure_ascii=False))
        if nm == NAME:
            res["by_conf"] = {str(k): {x: v for x, v in _measure(truth, pr, k).items() if x != "per_class"} for k in (0.2, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6)}
            val = {f: t for f, t in _truth("val").items() if t["boxes"]}  # eşik doğrulama bölümünde seçilir, teste bakılarak değil
            vp = _predict(path, val, size)
            res["val_by_conf"] = {str(k): {x: v for x, v in _measure(val, vp, k).items() if x != "per_class"} for k in (0.2, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6)}
            res["shrink"] = {str(s): {x: v for x, v in _measure(truth, _predict(path, truth, size, s), conf).items() if x != "per_class"}
                             for s in (0.5, 0.25)}
    v = Y(str(MODELS / f"{NAME}.pt")).val(data=str(YOLO / "tree" / "data.yaml"), split="test", imgsz=IMGSZ, batch=8, plots=False, verbose=False,
                                          device=cfg()["training"]["device"], project=str(RUNS / "eval"), name="agac_test", exist_ok=True)
    res["models"][NAME].update(mAP50=round(float(v.box.map50), 3), mAP50_95=round(float(v.box.map), 3))
    (OUTPUTS / "tree_results.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["train", "evaluate", "export"])
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--name", default=NAME, choices=[NAME, "agac_yolo11n"], help="agac_yolo11n: telefonda çalışan küçük model")
    a = ap.parse_args()
    if a.cmd == "train":
        train(a.epochs, a.batch, a.name)
    elif a.cmd == "evaluate":
        evaluate()
    elif a.cmd == "export":
        export()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
