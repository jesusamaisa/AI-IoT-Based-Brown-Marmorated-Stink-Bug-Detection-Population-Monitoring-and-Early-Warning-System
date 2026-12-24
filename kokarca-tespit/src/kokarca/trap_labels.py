"""Gözle düzeltilmiş tuzak etiketlerinden ayrı bir eğitim kümesi kurar.

  python -m kokarca.trap_labels        -> data/trap_reviewed/{images,labels}, data/yolo/trap_v2/

Otomatik ön-etiketlerde mandal, feromon kapsülü, sinek ve yaprak da kokarca sayılıyordu. Buradaki küme
data/labels_reviewed/trap_train.json dosyasındaki elle ayrılmış kutuları kullanır:
  kokarca -> sınıf 0, yesil -> 1, diger -> 3, bocek_degil -> etiketsiz (arka plan),
  emin_degil -> görüntüde gri ile kapatılır; model oradan ne olumlu ne olumsuz örnek öğrenir.
Asıl data/labels ve data/images klasörlerine dokunulmaz. 79 test karesi bu kümeye girmez.
"""
from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, YOLO, classes
from .review import _overlap

SOURCE = DATA / "labels_reviewed" / "trap_train.json"
OUT = DATA / "trap_reviewed"
W, H = 1600, 1200
SMALL = 5000  # px²: bundan küçük otomatik 'kokarca' kutuları sinek boyundadır


def frame_labels(boxes: dict, auto: list[list[float]]) -> list[tuple[int, list[float]]]:
    """Elle ayrılmış kutular + onlarla çakışmayan otomatik küçük böcek kutuları -> [(sınıf, kutu)]"""
    out = [(0, b) for b in boxes["kokarca"]] + [(1, b) for b in boxes["yesil"]] + [(3, b) for b in boxes["diger"]]
    busy = [b for k in ("kokarca", "yesil", "diger", "bocek_degil", "emin_degil") for b in boxes[k]]
    for c, *b in auto:
        area = (b[2] - b[0]) * (b[3] - b[1])
        if int(c) == 0 and area >= SMALL:
            continue
        if any(o > 0.2 or inside > 0.5 for o, inside in (_overlap(b, x) for x in busy)):
            continue
        out.append((3, b))
    return out


def mask_unsure(img: np.ndarray, boxes: dict) -> np.ndarray:
    m = np.zeros(img.shape[:2], bool)
    for k, v in (("emin_degil", True), ("kokarca", False), ("yesil", False), ("diger", False)):
        for x1, y1, x2, y2 in boxes[k]:
            m[max(0, int(y1)):int(y2) + 1, max(0, int(x1)):int(x2) + 1] = v
    out = img.copy()
    out[m] = 114
    return out


def _auto(iid: str) -> list[list[float]]:
    p = DATA / "labels" / f"{iid}.txt"
    rows = [list(map(float, l.split())) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
    return [[c, (x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H] for c, x, y, w, h in rows]


def build() -> dict:
    src = json.loads(SOURCE.read_text(encoding="utf-8"))
    split = pd.read_csv(DATA / "meta" / "split.csv").set_index("image_id")
    for d in ("images", "labels"):
        (OUT / d).mkdir(parents=True, exist_ok=True)

    def trap(item):
        iid, boxes = item
        img = mask_unsure(cv2.imread(str(DATA / "images" / f"{iid}.jpg")), boxes)
        cv2.imwrite(str(OUT / "images" / f"{iid}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        lab = frame_labels(boxes, _auto(iid))
        lines = []
        for c, (x1, y1, x2, y2) in lab:
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W, x2), min(H, y2)
            lines.append(f"{c} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
        (OUT / "labels" / f"{iid}.txt").write_text("\n".join(lines), encoding="utf-8")
        return [c for c, _ in lab]

    assert all(split.loc[i, "split"] in ("train", "val") for i in src["kareler"]), "test karesi eğitime giremez"
    with ThreadPoolExecutor(8) as ex:
        used = [c for cs in ex.map(trap, src["kareler"].items()) for c in cs]
    lists = {"train": [], "val": []}
    for iid in src["kareler"]:
        lists[split.loc[iid, "split"]].append(iid)
    close = split[(split.kind == "closeup") & split.split.isin(["train", "val"])]
    for iid, r in close.iterrows():
        if iid in src["haric_yakin_cekim"] or not (DATA / "labels" / f"{iid}.txt").exists():
            continue
        shutil.copy2(DATA / "images" / f"{iid}.jpg", OUT / "images")
        shutil.copy2(DATA / "labels" / f"{iid}.txt", OUT / "labels")
        lists[r.split].append(iid)
    y = YOLO / "trap_v2"
    y.mkdir(parents=True, exist_ok=True)
    for k, ids in lists.items():
        (y / f"{k}.txt").write_text("\n".join((OUT / "images" / f"{i}.jpg").as_posix() for i in ids), encoding="utf-8")
    (y / "data.yaml").write_text(f"path: {y.as_posix()}\ntrain: train.txt\nval: val.txt\nnc: {len(classes())}\nnames: {classes()}\n",
                                 encoding="utf-8")
    info = {"train": len(lists["train"]), "val": len(lists["val"]), "kutular": {str(c): used.count(c) for c in sorted(set(used))}}
    print("[düzeltilmiş tuzak kümesi]", info)
    return info


if __name__ == "__main__":
    build()
