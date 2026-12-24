"""İkinci aşama: tür sınıflandırıcısı (tespit edilen kutu kırpıntısı -> tür).

Neden iki aşama?  Tuzak görüntülerinde böcekler küçük ve çoğunlukla kahverengi kokarca;
yeşil kokarca ve Nezara örnekleri tuzakta çok az. iNaturalist'ten indirilen binlerce
araştırma düzeyinde (uzman onaylı) fotoğrafla eğitilen bir sınıflandırıcı, tespit modelinin
bulduğu her böceğin türünü ikinci kez doğrular ve benzer türleri (Rhaphigaster nebulosa vb.)
"diğer" sınıfına ayırmayı öğrenir.

Veri:
  * data/external/inat/<sınıf>/*.jpg                (4 sınıf, CC lisanslı)
  * Enes'in yakın çekimlerinden kırpılmış kokarcalar (halyomorpha_halys)
  * internet görselleri (halyomorpha_halys, tüm görüntü)

  python -m kokarca.classifier build
  python -m kokarca.classifier train [--model yolo11s-cls.pt]
  python -m kokarca.classifier evaluate
"""
from __future__ import annotations

import argparse
import json
import shutil

import numpy as np
import pandas as pd
from PIL import Image

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, EXTERNAL, INTERIM, MODELS, OUTPUTS, RUNS, cfg, classes
from .dataset import IMAGES, load_inventory

CLS_DATA = DATA / "cls"


def build(seed: int = 0, max_side: int = 640) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    if CLS_DATA.exists():
        shutil.rmtree(CLS_DATA)
    rows = []

    def put(img: Image.Image, cls: str, name: str, split: str, origin: str):
        d = CLS_DATA / split / cls
        d.mkdir(parents=True, exist_ok=True)
        img = img.convert("RGB")
        img.thumbnail((max_side, max_side))
        img.save(d / f"{name}.jpg", quality=92)
        rows.append({"file": f"{split}/{cls}/{name}.jpg", "class": cls, "split": split, "origin": origin})

    # 1) iNaturalist: gözlem bazında rastgele bölme
    attr = pd.read_csv(EXTERNAL / "inat" / "attribution.csv")
    for r in attr.itertuples():
        p = EXTERNAL / "inat" / r._2 / r.file  # r._2 == class
        if not p.exists():
            continue
        u = rng.random()
        split = "test" if u < 0.15 else "val" if u < 0.30 else "train"
        try:
            put(Image.open(p), r._2, p.stem, split, f"inat:{r.taxon}")
        except Exception:  # noqa: BLE001
            continue

    # 2) Yakın çekimler: ön-etiket kutularından kırpıntı (yakın çekim zaman bloğuna göre bölünür)
    inv = load_inventory()
    split_map = {}
    sp = DATA / "meta" / "split.csv"
    if sp.exists():
        s = pd.read_csv(sp)
        split_map = dict(zip(s.image_id, s.split))
    pre = json.loads((INTERIM / "prelabels.json").read_text(encoding="utf-8"))
    for r in inv[inv.kind == "closeup"].itertuples():
        im = Image.open(IMAGES / f"{r.image_id}.jpg")
        for k, b in enumerate(pre[r.image_id]["boxes"]):
            w, h = b["x2"] - b["x1"], b["y2"] - b["y1"]
            pad = 0.15 * max(w, h)
            crop = im.crop((max(0, b["x1"] - pad), max(0, b["y1"] - pad),
                            min(im.width, b["x2"] + pad), min(im.height, b["y2"] + pad)))
            put(crop, "halyomorpha_halys", f"{r.image_id}_{k}", split_map.get(r.image_id, "train"), "closeup")

    # 3) İnternet görselleri (filigransız olanlar): tüm görüntü
    for r in inv[inv.kind == "web"].itertuples():
        put(Image.open(IMAGES / f"{r.image_id}.jpg"), "halyomorpha_halys", r.image_id,
            split_map.get(r.image_id, "train"), "web")

    df = pd.DataFrame(rows)
    df.to_csv(CLS_DATA / "manifest.csv", index=False)
    print(df.groupby(["split", "class"]).size().unstack(fill_value=0).to_string())
    return df


def train(model: str = "yolo11s-cls.pt", epochs: int = 30, imgsz: int = 320, name: str = "cls_yolo11s") -> None:
    from ultralytics import YOLO

    m = YOLO(model)
    m.train(data=str(CLS_DATA), epochs=epochs, imgsz=imgsz, batch=32, device=cfg()["training"]["device"],
            workers=4, project=str(RUNS / "classify"), name=name, exist_ok=True, patience=10, seed=0,
            verbose=False, plots=True)
    shutil.copy2(RUNS / "classify" / name / "weights" / "best.pt", MODELS / f"{name}.pt")
    (MODELS / f"{name}.json").write_text(json.dumps({"name": name, "weights": model, "imgsz": imgsz,
                                                     "epochs": epochs, "kind": "classify"}), encoding="utf-8")


def evaluate(name: str = "cls_yolo11s") -> dict:
    from sklearn.metrics import classification_report, confusion_matrix
    from ultralytics import YOLO

    m = YOLO(str(MODELS / f"{name}.pt"))
    names = m.names
    y_true, y_pred, origins = [], [], []
    man = pd.read_csv(CLS_DATA / "manifest.csv")
    test = man[man.split == "test"]
    for r in test.itertuples():
        res = m.predict(str(CLS_DATA / r.file), imgsz=320, verbose=False, device=cfg()["training"]["device"])[0]
        y_true.append(r._2)
        y_pred.append(names[int(res.probs.top1)])
        origins.append(r.origin)
    labels = [c for c in classes() if c in set(y_true) | set(y_pred)]
    rep = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    out = {"report": rep, "confusion": cm.tolist(), "labels": labels, "n_test": len(test)}
    # benzer türlerin (Rhaphigaster vb.) ne kadar 'kahverengi kokarca' sanıldığı
    sim = [(t, p) for t, p, o in zip(y_true, y_pred, origins) if o.startswith("inat:") and t == "diger_bocek"]
    out["lookalike_confused_as_halys"] = float(np.mean([p == "halyomorpha_halys" for _, p in sim])) if sim else None
    (OUTPUTS / "classifier_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(classification_report(y_true, y_pred, labels=labels, zero_division=0))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "train", "evaluate", "all"])
    ap.add_argument("--model", default="yolo11s-cls.pt")
    a = ap.parse_args()
    if a.cmd in ("build", "all"):
        build()
    if a.cmd in ("train", "all"):
        train(a.model)
    if a.cmd in ("evaluate", "all"):
        evaluate()
