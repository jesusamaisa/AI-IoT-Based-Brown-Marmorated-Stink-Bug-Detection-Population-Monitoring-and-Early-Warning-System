"""Eski ve yeni tuzak modellerinin aynı düzeltilmiş karelerde karşılaştırılması.

  python -m kokarca.trap_compare      -> outputs/trap_compare.json

Güven eşiği her model için ayrı ayrı, düzeltilmiş DOĞRULAMA karelerinde (en yüksek F1) seçilir; test karelerine
yalnızca ölçüm için bakılır. Ayrıca sabit 0,25 eşiğindeki sonuç da yazılır ki eşik seçiminin payı görülebilsin.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, MODELS, OUTPUTS, cfg
from .dataset import IMAGES
from .review import REVIEWED, score

TRAIN_REVIEWED = DATA / "labels_reviewed" / "trap_train.json"
VAL_LIST = DATA / "yolo" / "trap_v2" / "val.txt"
OUT = OUTPUTS / "trap_compare.json"
MODELS_ = ["yolo11s_all", "yolo11n_all", "tuzak2_yolo11s"]
PHONE = [("yolo11n_all", 640), ("yolo11n_all", 1024), ("tuzak2_yolo11s", 640), ("tuzak2_yolo11s", 1024)]  # ONNX boyutları
GRID = [round(x, 2) for x in np.arange(0.10, 0.81, 0.05)]


def parts(truth: dict) -> dict:
    return {"all": truth, "day": {k: v for k, v in truth.items() if "_day_" in k},
            "night": {k: v for k, v in truth.items() if "_night_" in k}}


def val_truth() -> dict:
    """Doğrulama tuzak kareleri (yakın çekim ve internet görselleri hariç)."""
    ids = {Path(l).stem for l in VAL_LIST.read_text(encoding="utf-8").splitlines() if l.strip()}
    rev = json.loads(TRAIN_REVIEWED.read_text(encoding="utf-8"))["kareler"]
    return {k: v for k, v in rev.items() if k in ids}


def predict(name: str, ids, conf: float = 0.05, imgsz: int | None = None) -> dict:
    from ultralytics import YOLO
    meta = json.loads((MODELS / f"{name}.json").read_text(encoding="utf-8"))
    m, out = YOLO(str(MODELS / f"{name}.pt")), {}
    for iid in ids:
        b = m.predict(str(IMAGES / f"{iid}.jpg"), imgsz=imgsz or meta.get("imgsz", 1024), conf=conf, iou=0.5, max_det=1000,
                      verbose=False, device=cfg()["training"]["device"])[0].boxes
        out[iid] = [[*x, c] for x, c, k in zip(b.xyxy.tolist(), b.conf.tolist(), b.cls.tolist()) if int(k) == 0]
    return out


def f1(s: dict) -> float:
    p, r = s["precision"], s["recall"]
    return 2 * p * r / (p + r) if p + r else 0.0


def best_threshold(truth: dict, preds: dict) -> tuple[float, list]:
    """En yüksek F1; eşitlikte düşük eşik seçilir."""
    curve = [(c, score(truth, preds, conf=c)) for c in GRID]
    c = max(curve, key=lambda t: (round(f1(t[1]), 4), -t[0]))[0]
    return c, [{"conf": c_, "f1": round(f1(s), 3), "mae": s["count_mae"], "p": s["precision"], "r": s["recall"]} for c_, s in curve]


def cpu_ms(name: str, size: int) -> dict:
    """Telefona konan ONNX dosyasının boyutu ve tek iş parçacığında süresi (telefonda da tek iş parçacığı çalışır)."""
    import time
    import onnxruntime as ort
    p = MODELS / f"{name}_{size}.onnx"
    if not p.exists():
        return {}
    o = ort.SessionOptions()
    o.intra_op_num_threads = 1
    s = ort.InferenceSession(str(p), o, providers=["CPUExecutionProvider"])
    x, t = {s.get_inputs()[0].name: np.random.rand(1, 3, size, size).astype(np.float32)}, []
    for _ in range(6):
        t0 = time.perf_counter()
        s.run(None, x)
        t.append(time.perf_counter() - t0)
    return {"size_MB": round(p.stat().st_size / 1e6, 1), "cpu_ms": round(float(np.median(t[1:])) * 1000)}


def phone(test: dict, val: dict) -> list:
    rows = []
    for name, size in PHONE:
        if not (MODELS / f"{name}.pt").exists():
            continue
        thr, _ = best_threshold(val, predict(name, val, imgsz=size))
        s = score(test, predict(name, test, imgsz=size), conf=thr)
        rows.append({"model": name, "imgsz": size, "threshold": thr, **s, **cpu_ms(name, size)})
        print("[telefon]", rows[-1])
    return rows


def raw_counts(test: dict, runs: list) -> dict:
    """Ekranda görünen ham sayı. score() emin olunmayan alanları saymaz; burada onlar da sayılır.
    in_range: sayı, kesin böcek ile kesin + emin olunmayan böcek arasında kalan karelerin payı."""
    t = np.array([len(v["kokarca"]) for v in test.values()])
    u = np.array([len(v["emin_degil"]) for v in test.values()])
    out = {"true": round(float(t.mean()), 2), "unsure": round(float(u.mean()), 2)}
    for name, thr in runs:
        p = predict(name, test)
        c = np.array([sum(b[4] >= thr for b in p[i]) for i in test])
        off = np.maximum(0, t - c) + np.maximum(0, c - (t + u))
        out[f"{name}@{thr:.2f}"] = {"per_frame": round(float(c.mean()), 2), "mae_certain": round(float(np.abs(c - t).mean()), 2),
                                    "out_of_range": round(float(off.mean()), 2), "in_range": round(float((off == 0).mean()), 2)}
    return out


def run(names=None) -> dict:
    test, val = json.loads(REVIEWED.read_text(encoding="utf-8"))["kareler"], val_truth()
    assert not set(test) & set(val), "test karesi doğrulamaya sızmış"
    res = {"test_frames": len(test), "val_frames": len(val), "models": {}}
    for name in names or MODELS_:
        if not (MODELS / f"{name}.pt").exists():
            continue
        thr, curve = best_threshold(val, predict(name, val))
        pt = predict(name, test)
        res["models"][name] = {
            "threshold": thr, "val_curve": curve,
            "test": {k: score(t, pt, conf=thr) for k, t in parts(test).items()},
            "test_025": {k: score(t, pt, conf=0.25) for k, t in parts(test).items()},
            "per_frame": {i: [len(t["kokarca"]), int(score({i: t}, {i: pt[i]}, conf=thr)["counted_per_frame"])] for i, t in test.items()}}
        print(f"{name:16s} eşik {thr:.2f}", res["models"][name]["test"]["all"])
        print(f"{'':16s} 0.25 ", res["models"][name]["test_025"]["all"])
    return res


if __name__ == "__main__":
    r = run(sys.argv[1:] or None)
    if not sys.argv[1:]:
        r["phone"] = phone(json.loads(REVIEWED.read_text(encoding="utf-8"))["kareler"], val_truth())
        r["raw_counts"] = raw_counts(json.loads(REVIEWED.read_text(encoding="utf-8"))["kareler"], [("yolo11s_all", 0.25)] + [(m, r["models"][m]["threshold"]) for m in ("yolo11s_all", "tuzak2_yolo11s")])
        OUT.write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
