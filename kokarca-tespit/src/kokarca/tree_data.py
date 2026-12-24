"""Ağaç/yaprak modeli için veri: doğa fotoğraflarını kutula ve YOLO veri setine çevir.

  tools/box-venv/Scripts/python.exe -m kokarca.tree_data box      # iNaturalist fotoğraflarını otomatik kutula
  tools/box-venv/Scripts/python.exe -m kokarca.tree_data box --stage   # yumurta/nimf fotoğraflarını kutula
  python -m kokarca.tree_data build                               # data/yolo/tree veri setini kur
  python -m kokarca.tree_data haly <klasör>                       # indirilen Haly.ID setini veri setine kat

Kutulama: açık kaynak GroundingDINO (IDEA-Research/grounding-dino-tiny) "insect" kutularını bulur; tür adı
iNaturalist'teki topluluk onaylı etiketten gelir. Bölme sınıflandırıcıyla aynıdır (data/cls/manifest.csv), böylece
bir gözlem hem eğitimde hem testte bulunmaz ve tür modeliyle karşılaştırma adil olur.

Sınıflar: projenin 4 sınıfı + "yumurta_kumesi" (yaprağa bırakılmış yumurtalar ve üstünde toplu duran yeni yavrular).

Gözle düzeltme: data/tree/review.csv (file,action) — drop: kullanma | kume: bütün kutular yumurta kümesi |
bocek: bütün kutular fotoğrafın türü.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd
from PIL import Image

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, EXTERNAL, YOLO, classes

TREE = DATA / "tree"
BOXES = TREE / "boxes.json"
STAGE_BOXES = TREE / "boxes_stage.json"
CLUSTER = "yumurta_kumesi"
STAGE_DIR = EXTERNAL / "inat_stage"
REVIEW = TREE / "review.csv"
MODEL_ID = "IDEA-Research/grounding-dino-tiny"
MIN_SCORE = 0.30


# --------------------------------------------------------------------------- otomatik kutulama
def box(limit: int | None = None, batch: int = 1, weights: str | None = None, stage: bool = False) -> None:
    import torch
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    TREE.mkdir(exist_ok=True)
    dst, src = (STAGE_BOXES, STAGE_DIR) if stage else (BOXES, EXTERNAL / "inat")
    done = json.loads(dst.read_text(encoding="utf-8")) if dst.exists() else {}
    attr = pd.read_csv(src / "attribution.csv")
    todo = [(r["class"], r["file"]) for _, r in attr.iterrows()
            if r["file"] not in done and (src / r["class"] / r["file"]).exists()][:limit]
    stage_of = dict(zip(attr.file, attr.stage)) if stage else {}
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    proc = AutoProcessor.from_pretrained(weights or MODEL_ID)
    proc.image_processor.size = {"shortest_edge": 640, "longest_edge": 960}  # 6 GB ekran kartına sığsın
    model = AutoModelForZeroShotObjectDetection.from_pretrained(weights or MODEL_ID).to(dev).eval()
    for i in range(0, len(todo), batch):
        part = todo[i:i + batch]
        ims = [Image.open(src / c / f).convert("RGB") for c, f in part]
        inp = proc(images=ims, text=["insect eggs. egg cluster. insect." if stage_of.get(f) == "yumurta" else "insect. bug." for _, f in part], return_tensors="pt", padding=True).to(dev)
        with torch.inference_mode(), torch.autocast(dev, enabled=dev == "cuda"):
            out = model(**inp)
        res = proc.post_process_grounded_object_detection(out, inp.input_ids, box_threshold=0.2, text_threshold=0.2,
                                                          target_sizes=[im.size[::-1] for im in ims])
        for (c, f), im, r in zip(part, ims, res):
            done[f] = {"cls": c, "w": im.width, "h": im.height, "stage": stage_of.get(f, ""), "names": list(r["labels"]),
                       "boxes": [[round(v, 1) for v in b] + [round(float(s), 3)]
                                 for b, s in zip(r["boxes"].tolist(), r["scores"].tolist())]}
        if (i // batch) % 25 == 0:
            dst.write_text(json.dumps(done), encoding="utf-8")
            print(f"[kutu] {i + len(part)}/{len(todo)}", flush=True)
    dst.write_text(json.dumps(done), encoding="utf-8")
    print(f"[kutu] toplam {len(done)} fotoğraf")


def _area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _inter(a, b) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def pick(boxes: list, w: int, h: int) -> list:
    """Kararlı kutular: düşük skoru, tüm kareyi kaplayanı ve birbirinin kopyasını at."""
    if not boxes:
        return []
    top = max(b[4] for b in boxes)
    keep = []
    for b in sorted(boxes, key=lambda b: -b[4]):
        if b[4] < max(MIN_SCORE, 0.6 * top) or _area(b) > 0.95 * w * h or _area(b) < 0.0004 * w * h:
            continue
        # iki ayrı böceği birden saran kutu ya da aynı böceğin ikinci kutusu
        if any(_inter(b, k) > 0.6 * min(_area(b), _area(k)) for k in keep):
            continue
        keep.append(b)
    return keep


# --------------------------------------------------------------------------- veri seti
def tree_classes() -> list[str]:
    return classes() + [CLUSTER]


def _cluster(d: dict) -> list:
    """Evre fotoğrafı: 'egg' kutusuna değen/yakın duran yavru kutuları onunla tek kümede birleşir, uzaktakiler böcek kalır."""
    names, bs = d.get("names") or [], pick(d["boxes"], d["w"], d["h"])
    egg = [d["boxes"].index(b) < len(names) and "egg" in names[d["boxes"].index(b)] for b in bs]
    groups = [list(b[:4]) for b, e in zip(bs, egg) if e]
    rest = [list(b[:4]) for b, e in zip(bs, egg) if not e]
    moved = bool(groups)
    while moved:
        moved = False
        for g in groups:
            m = 0.15 * max(g[2] - g[0], g[3] - g[1])
            for b in rest:
                if b[0] < g[2] + m and b[2] > g[0] - m and b[1] < g[3] + m and b[3] > g[1] - m:
                    g[:] = [min(g[0], b[0]), min(g[1], b[1]), max(g[2], b[2]), max(g[3], b[3])]
                    rest.remove(b)
                    moved = True
                    break
    return [(CLUSTER, g) for g in groups] + [(d["cls"], b) for b in rest]


def selected() -> dict:
    """{dosya: {cls, w, h, stage, root, boxes: [(sınıf, kutu)]}} — gözle düzeltmeler uygulanmış."""
    rev = dict(pd.read_csv(REVIEW)[["file", "action"]].values) if REVIEW.exists() else {}
    out = {}
    for src, root in ((BOXES, EXTERNAL / "inat"), (STAGE_BOXES, STAGE_DIR)):
        if not src.exists():
            continue
        for f, d in json.loads(src.read_text(encoding="utf-8")).items():
            act = rev.get(f, "")
            if act == "drop":
                continue
            if act == "kume":
                bs = [(CLUSTER, b[:4]) for b in pick(d["boxes"], d["w"], d["h"])]
            elif d.get("names"):
                bs = _cluster(d)
            else:
                bs = [(d["cls"], b[:4]) for b in pick(d["boxes"], d["w"], d["h"])]
            c = CLUSTER if any(k == CLUSTER for k, _ in bs) else d["cls"]
            if bs:
                out[f] = {"cls": c, "w": d["w"], "h": d["h"], "stage": d.get("stage", ""), "root": root / d["cls"], "boxes": bs}
    return out


def _hash_split(f: str) -> str:
    import hashlib
    q = int(hashlib.md5(f.encode()).hexdigest(), 16) % 100
    return "train" if q < 70 else "val" if q < 85 else "test"


def _background(d: dict) -> tuple | None:
    """Böceksiz en büyük kenar şeridi (x1, y1, x2, y2); boş yaprağa kutu çizmemeyi öğretmek ve ölçmek için."""
    w, h, m = d["w"], d["h"], 12
    bs = [b for _, b in d["boxes"]]
    x1, y1, x2, y2 = min(b[0] for b in bs) - m, min(b[1] for b in bs) - m, max(b[2] for b in bs) + m, max(b[3] for b in bs) + m
    c = [r for r in ((0, 0, x1, h), (x2, 0, w, h), (0, 0, w, y1), (0, y2, w, h)) if min(r[2] - r[0], r[3] - r[1]) >= 180]
    return max(c, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]), default=None)


def build() -> pd.DataFrame:
    man = pd.read_csv(DATA / "cls" / "manifest.csv")
    split = {Path(f).name: s for f, s in zip(man.file, man.split)}
    # evre fotoğraflarında bölme fotoğrafçıya göre: aynı kişinin seri çekimleri iki bölüme dağılmasın
    author = pd.read_csv(STAGE_DIR / "attribution.csv").set_index("file").attribution.to_dict() if STAGE_DIR.exists() else {}
    cls = tree_classes()
    img_dir, lab_dir = TREE / "images", TREE / "labels"
    img_dir.mkdir(parents=True, exist_ok=True)
    lab_dir.mkdir(exist_ok=True)
    rows = []
    for f, d in selected().items():
        dst, w, h = img_dir / f, d["w"], d["h"]
        if not dst.exists():
            shutil.copy2(d["root"] / f, dst)
        (lab_dir / f"{dst.stem}.txt").write_text("\n".join(
            f"{cls.index(c)} {(b[0] + b[2]) / 2 / w:.6f} {(b[1] + b[3]) / 2 / h:.6f} {(b[2] - b[0]) / w:.6f} {(b[3] - b[1]) / h:.6f}"
            for c, b in d["boxes"]), encoding="utf-8")
        # evre fotoğrafları eski kümedeki gözlemleri içermez (stage_data.fetch); bu yüzden ayrı bölünebilir
        sp = split.get(f) or _hash_split(str(author.get(f, f)))
        bg = _background(d)
        if bg and int(dst.stem.split("_")[-1]) % 2 == 0:  # her iki uygun fotoğraftan birinden
            Image.open(dst).convert("RGB").crop([int(v) for v in bg]).save(img_dir / f"bos_{f}", quality=92)
            (lab_dir / f"bos_{dst.stem}.txt").write_text("", encoding="utf-8")
            rows.append({"file": f"bos_{f}", "class": "bos", "split": sp, "boxes": 0, "source": "arka plan", "stage": ""})
        rows.append({"file": f, "class": d["cls"], "split": sp, "boxes": len(d["boxes"]),
                     "source": "evre" if d["root"].parent == STAGE_DIR else "inat", "stage": d["stage"]})
    hal = TREE / "haly_manifest.csv"
    if hal.exists():
        rows += pd.read_csv(hal).to_dict("records")
    df = pd.DataFrame(rows)
    d = YOLO / "tree"
    d.mkdir(parents=True, exist_ok=True)
    for sp in ("train", "val", "test"):
        (d / f"{sp}.txt").write_text("\n".join((img_dir / f).resolve().as_posix() for f in df[df.split == sp].file), encoding="utf-8")
    (d / "data.yaml").write_text(f"path: {d.resolve().as_posix()}\ntrain: train.txt\nval: val.txt\ntest: test.txt\n"
                                 f"nc: {len(cls)}\nnames: {cls}\n", encoding="utf-8")
    df.to_csv(TREE / "manifest.csv", index=False)
    print(df.groupby(["split", "class"]).agg(foto=("file", "size"), kutu=("boxes", "sum")).unstack(0).to_string())
    return df


# --------------------------------------------------------------------------- Haly.ID
def haly(folder: str, tile: int = 1024) -> None:
    """Haly.ID (doi:10.5281/zenodo.18045392, CC BY 4.0) YOLO etiketli görüntülerini veri setine katar.

    Drone görüntülerinde böcek çok küçüktür; bu yüzden kutu içeren bölgeler `tile` piksellik karelere kesilir.
    Bölme yıla/klasöre göre yapılır: aynı uçuşun kareleri eğitim ve teste dağılmaz.
    """
    root = Path(folder)
    img_dir, lab_dir = TREE / "images", TREE / "labels"
    img_dir.mkdir(parents=True, exist_ok=True)
    lab_dir.mkdir(exist_ok=True)
    labels = {p.stem: p for p in root.rglob("*.txt") if p.name not in ("classes.txt", "README.txt")}
    groups, rows = {}, []
    for p in sorted(q for q in root.rglob("*") if q.suffix.lower() in (".jpg", ".jpeg", ".png")):
        if p.stem in labels:
            groups.setdefault(str(p.parent.relative_to(root)), []).append(p)
    if not groups:
        print("[haly] YOLO etiketli görüntü bulunamadı; klasörü açılmış hâliyle verin")
        return
    names = sorted(groups)
    for gi, g in enumerate(names):
        seq = groups[g]
        for k, p in enumerate(seq):
            # tek klasör varsa zaman sırasına göre son %15 test; birden çoksa klasör bütün olarak atanır
            q = k / len(seq) if len(names) < 4 else (gi + 0.5) / len(names)
            sp = "train" if q < 0.7 else "val" if q < 0.85 else "test"
            lines = [list(map(float, l.split()[:5])) for l in labels[p.stem].read_text().splitlines() if len(l.split()) >= 5]
            if not lines:
                continue
            im = Image.open(p).convert("RGB")
            W, H = im.size
            px = [((x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H) for _, x, y, w, h in lines]
            used = set()
            for i, b in enumerate(px):
                if i in used:
                    continue
                x0 = int(min(max(0, (b[0] + b[2]) / 2 - tile / 2), max(0, W - tile)))
                y0 = int(min(max(0, (b[1] + b[3]) / 2 - tile / 2), max(0, H - tile)))
                tw, th = min(tile, W), min(tile, H)
                out = []
                for j, c in enumerate(px):
                    cc = (max(c[0], x0), max(c[1], y0), min(c[2], x0 + tw), min(c[3], y0 + th))
                    if _area(cc) > 0.5 * _area(c) > 0:
                        used.add(j)
                        out.append(f"0 {((cc[0] + cc[2]) / 2 - x0) / tw:.6f} {((cc[1] + cc[3]) / 2 - y0) / th:.6f} "
                                   f"{(cc[2] - cc[0]) / tw:.6f} {(cc[3] - cc[1]) / th:.6f}")
                name = f"haly_{gi:02d}_{p.stem}_{i}"
                im.crop((x0, y0, x0 + tw, y0 + th)).save(img_dir / f"{name}.jpg", quality=92)
                (lab_dir / f"{name}.txt").write_text("\n".join(out), encoding="utf-8")
                rows.append({"file": f"{name}.jpg", "class": "halyomorpha_halys", "split": sp, "boxes": len(out), "source": "haly"})
    pd.DataFrame(rows).to_csv(TREE / "haly_manifest.csv", index=False)
    print(f"[haly] {len(rows)} kare hazır; şimdi: python -m kokarca.tree_data build")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["box", "build", "haly"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--stage", action="store_true", help="yumurta/nimf fotoğrafları")
    ap.add_argument("--weights", help="GroundingDINO klasörü (indirilmişse)")
    a = ap.parse_args()
    if a.cmd == "box":
        box(a.limit, weights=a.weights, stage=a.stage)
    elif a.cmd == "build":
        build()
    elif a.cmd == "haly" and a.path:
        haly(a.path)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
