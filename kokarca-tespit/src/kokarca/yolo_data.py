"""YOLO veri seti oluşturma (zaman bloklu bölme).

Neden zaman bloklu?  Tuzak kamerası ardışık karelerde neredeyse aynı sahneyi çeker.
Rastgele bölmede komşu kareler hem eğitim hem testte bulunur ve başarı yapay olarak şişer
(veri sızıntısı). Bu yüzden her koşul (gece/gündüz) zaman sırasına göre 20 bloğa ayrılır ve
bloklar bütün halinde train/val/test kümelerine atanır.

Etiket önceliği:  data/labels_manual (elle)  >  data/interim/prelabels.json (otomatik)

Çıktılar:
  data/labels/<image_id>.txt          aktif etiketler (Ultralytics images->labels kuralı)
  data/yolo/<ad>/{train,val,test}.txt + data.yaml   (ad: all, day, night, manual)
  data/meta/split.csv

Kullanım:  python -m kokarca.yolo_data [--only-manual]
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, INTERIM, META, YOLO, classes
from .dataset import IMAGES, load_inventory
from .labelstudio import MANUAL

LABELS = DATA / "labels"
LABELS.mkdir(exist_ok=True)

TEST_BLOCKS = {3, 10, 17}
VAL_BLOCKS = {6, 13, 19}
N_BLOCKS = 20


def assign_splits(inv: pd.DataFrame, seed: int = 42) -> pd.Series:
    split = pd.Series("train", index=inv.index)
    rng = np.random.default_rng(seed)
    for (kind, cond), g in inv.groupby(["kind", "condition"]):
        g = g.sort_values("seq")
        if kind in ("trap", "closeup"):
            blocks = (np.arange(len(g)) * N_BLOCKS // len(g))
            split.loc[g.index] = ["test" if b in TEST_BLOCKS else "val" if b in VAL_BLOCKS else "train"
                                  for b in blocks]
        else:
            r = rng.random(len(g))
            split.loc[g.index] = np.where(r < 0.15, "test", np.where(r < 0.30, "val", "train"))
    return split


def write_labels(only_manual: bool = False) -> pd.DataFrame:
    inv = load_inventory()
    pre = json.loads((INTERIM / "prelabels.json").read_text(encoding="utf-8"))
    cls = classes()
    src = []
    for r in inv.itertuples():
        man = MANUAL / f"{r.image_id}.txt"
        dst = LABELS / f"{r.image_id}.txt"
        if (MANUAL / f"{r.image_id}.skip").exists():
            src.append("skip")
            dst.unlink(missing_ok=True)
            continue
        if man.exists():
            dst.write_text(man.read_text(encoding="utf-8"), encoding="utf-8")
            src.append("manual")
            continue
        if only_manual:
            src.append("none")
            dst.unlink(missing_ok=True)
            continue
        p = pre.get(r.image_id)
        if not p or not p["boxes"]:
            src.append("none")
            dst.unlink(missing_ok=True)
            continue
        w, h = p["width"], p["height"]
        lines = [f"{cls.index(b['cls'])} {(b['x1'] + b['x2']) / 2 / w:.6f} {(b['y1'] + b['y2']) / 2 / h:.6f} "
                 f"{(b['x2'] - b['x1']) / w:.6f} {(b['y2'] - b['y1']) / h:.6f}" for b in p["boxes"]]
        dst.write_text("\n".join(lines), encoding="utf-8")
        src.append("auto")
    inv["label_source"] = src
    return inv


def build(only_manual: bool = False) -> pd.DataFrame:
    inv = write_labels(only_manual)
    inv["split"] = assign_splits(inv)
    usable = inv[inv.label_source.isin(["manual", "auto"])]
    cls = classes()

    def write_set(name, df):
        d = YOLO / name
        d.mkdir(parents=True, exist_ok=True)
        for sp in ("train", "val", "test"):
            paths = [str((IMAGES / f"{i}.jpg").resolve()).replace("\\", "/") for i in df[df.split == sp].image_id]
            (d / f"{sp}.txt").write_text("\n".join(paths), encoding="utf-8")
        yaml = (f"path: {d.resolve().as_posix()}\ntrain: train.txt\nval: val.txt\ntest: test.txt\n"
                f"nc: {len(cls)}\nnames: {cls}\n")
        (d / "data.yaml").write_text(yaml, encoding="utf-8")
        c = df.groupby("split").size().to_dict()
        print(f"[yolo] {name:7s} {c}")

    write_set("all", usable)
    write_set("trap", usable[usable.kind == "trap"])
    write_set("day", usable[(usable.kind == "trap") & (usable.condition == "day")])
    write_set("night", usable[(usable.kind == "trap") & (usable.condition == "night")])
    man = usable[usable.label_source == "manual"]
    if len(man) >= 20:
        write_set("manual", man)
    # test alt kümeleri (gece/gündüz ayrı değerlendirme için)
    for cond in ("day", "night"):
        sub = usable[(usable.kind == "trap") & (usable.condition == cond) & (usable.split == "test")]
        (YOLO / "all" / f"test_{cond}.txt").write_text(
            "\n".join(str((IMAGES / f"{i}.jpg").resolve()).replace("\\", "/") for i in sub.image_id), encoding="utf-8")
    inv[["image_id", "kind", "condition", "split", "label_source"]].to_csv(META / "split.csv", index=False)
    print(inv.groupby(["label_source"]).size().to_string())
    return inv


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-manual", action="store_true")
    build(ap.parse_args().only_manual)
