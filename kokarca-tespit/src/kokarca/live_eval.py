"""Canlı kamera için küçük girişli modeller: doğruluk ve hız.

  python -m kokarca.live_eval export     -> models/agac_yolo11n_{320,416}.onnx
  python -m kokarca.live_eval measure    -> outputs/live_eval.json

Eşik her boyut için doğrulama bölümünde (en yüksek F1) seçilir, test bölümüne yalnızca ölçüm için bakılır.
"Türü belirsiz" kuralının eşiği de doğrulamada seçilir. Süre bu bilgisayarın işlemcisinde ölçülür; telefon süresi değildir.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import MODELS, OUTPUTS
from .tree_train import TREE, _measure, _overlap, _truth, tree_classes

NAME, SIZES = "agac_yolo11n", (320, 416, 640)
SURE = 0.95  # adı söylenen böceklerde doğrulama bölümünde aranan tür doğruluğu
GRID = [round(x, 2) for x in np.arange(0.2, 0.71, 0.05)]


def export() -> None:
    from ultralytics import YOLO
    for s in SIZES[:2]:
        out = YOLO(str(MODELS / f"{NAME}.pt")).export(format="onnx", imgsz=s, simplify=True, dynamic=False, opset=17, device="cpu")
        shutil.move(out, MODELS / f"{NAME}_{s}.onnx")


def _session(path: Path, threads: int = 4):
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads, o.inter_op_num_threads = threads, 1
    return ort.InferenceSession(str(path), o, providers=["CPUExecutionProvider"])


def predict(path: Path, size: int, files, shrink: float = 1.0) -> dict:
    """Telefondakiyle aynı ön işleme (kare tuval, 114 gri) ve üst üste binen kutuların elenmesi."""
    import cv2
    ss, names, out = _session(path), tree_classes(), {}
    for f in files:
        im = cv2.imdecode(np.fromfile(str(TREE / "images" / f), np.uint8), cv2.IMREAD_COLOR)
        h, w = im.shape[:2]
        r = min(size / w, size / h) * shrink  # shrink < 1: uzaktan çekim benzetimi
        nw, nh = round(w * r), round(h * r)
        px, py = (size - nw) // 2, (size - nh) // 2
        c = np.full((size, size, 3), 114, np.uint8)
        c[py:py + nh, px:px + nw] = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA)
        o = ss.run(None, {ss.get_inputs()[0].name: (c[:, :, ::-1].transpose(2, 0, 1)[None] / 255).astype(np.float32)})[0][0].T
        s = o[:, 4:].max(1)
        o, s = o[s >= 0.05], s[s >= 0.05]
        k = o[:, 4:].argmax(1)
        top2 = np.sort(o[:, 4:], 1)[:, -2]
        b = np.stack([(o[:, 0] - o[:, 2] / 2 - px) / nw, (o[:, 1] - o[:, 3] / 2 - py) / nh,
                      (o[:, 0] + o[:, 2] / 2 - px) / nw, (o[:, 1] + o[:, 3] / 2 - py) / nh], 1).clip(0, 1)
        keep = []
        for i in np.argsort(-s):
            if all(_overlap(b[i], b[j])[0] <= 0.5 for j in keep):
                keep.append(i)
        out[f] = [[*b[i].tolist(), float(s[i]), names[k[i]], float(top2[i])] for i in keep]
    return out


def f1(m: dict) -> float:
    p, r = m["precision_any"], m["recall_any"]
    return 2 * p * r / (p + r) if p + r else 0.0


def ms(path: Path, size: int, threads: int, n: int = 25) -> float:
    ss = _session(path, threads)
    x = {ss.get_inputs()[0].name: np.random.default_rng(0).random((1, 3, size, size), np.float32)}
    for _ in range(3):
        ss.run(None, x)
    t = []
    for _ in range(n):
        a = time.perf_counter()
        ss.run(None, x)
        t.append((time.perf_counter() - a) * 1000)
    return round(float(np.median(t)), 1)


def species(truth: dict, preds: dict, conf: float, sure: float) -> dict:
    """Doğru yerde bulunan kutularda tür adı: sure altında kalanlar 'türü belirsiz' sayılır."""
    said = ok = hidden = wrong_hidden = 0
    for f, t in truth.items():
        used = set()
        for p in sorted((q for q in preds[f] if q[4] >= conf), key=lambda q: -q[4]):
            b, k = max(((_overlap(p, g)[0], k) for k, g in enumerate(t["boxes"]) if k not in used), default=(0, -1))
            if b < 0.5:
                continue
            used.add(k)
            right = p[5] == t["cls"][k]
            if p[4] >= sure:
                said, ok = said + 1, ok + right
            else:
                hidden, wrong_hidden = hidden + 1, wrong_hidden + (not right)
    return {"sure": sure, "tur_soylenen": said, "dogruluk": round(ok / max(1, said), 3), "belirsiz": hidden,
            "belirsizlerin_yanlis_orani": round(wrong_hidden / max(1, hidden), 3)}


def one(s: int) -> dict:
    val, test = _truth("val"), _truth("test")
    vt, tt = ({f: t for f, t in x.items() if t["boxes"]} for x in (val, test))
    empty = [f for f, t in test.items() if not t["boxes"]]
    p = MODELS / f"{NAME}_{s}.onnx"
    vp, tp = predict(p, s, vt), predict(p, s, [*tt, *empty])
    conf = max(GRID, key=lambda c: f1(_measure(vt, vp, c)))
    grid = [species(vt, vp, conf, x) for x in [round(v, 2) for v in np.arange(conf, 0.91, 0.05)]]
    sure = next((g["sure"] for g in grid if g["dogruluk"] >= SURE), 0.9)
    m = {k: v for k, v in _measure(tt, tp, conf).items() if k != "per_class"}
    return {"esik": conf, "dogrulama_f1": round(f1(_measure(vt, vp, conf)), 3), "test": m,
                            "bos_yanlis_alarm": [sum(any(q[4] >= conf for q in tp[f]) for f in empty), len(empty)],
                            "tur": species(tt, tp, conf, sure), "tur_hepsi": species(tt, tp, conf, conf),
                            "uzak": {str(k): {x: v for x, v in _measure(tt, predict(p, s, tt, k), conf).items() if x in ("recall_any", "precision_any")} for k in (0.5, 0.25)},
            "MB": round(p.stat().st_size / 1e6, 1)}


def measure() -> dict:
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as ex:
        res = {"not": "Süreler bilgisayar işlemcisindedir (ms, ortanca).", "boyut": dict(zip(map(str, SIZES), ex.map(one, SIZES)))}
    for s in SIZES:  # süre, başka iş çalışmazken ölçülür
        r = res["boyut"][str(s)]
        r["ms_1"], r["ms_4"] = (ms(MODELS / f"{NAME}_{s}.onnx", s, t) for t in (1, 4))
        print(s, json.dumps(r, ensure_ascii=False))
    (OUTPUTS / "live_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return res


if __name__ == "__main__":
    {"export": export, "measure": measure}[sys.argv[1] if len(sys.argv) > 1 else "measure"]()
