"""Label Studio / Roboflow entegrasyonu.

  python -m kokarca.labelstudio export            -> görev dosyaları (ön-etiketli) + arayüz ayarı
  python -m kokarca.labelstudio export --source model   -> ön-etiket olarak eğitilmiş modelin tahminleri
  python -m kokarca.labelstudio import <export.json>   -> Label Studio JSON dışa aktarımını içe al
  python -m kokarca.labelstudio import-yolo <klasör>   -> Roboflow/LS YOLO dışa aktarımını içe al
  python -m kokarca.labelstudio roboflow          -> Roboflow'a yüklenecek YOLO paketi (zip)
  python -m kokarca.labelstudio status            -> kaç görsel elle etiketlendi

Elle etiketler data/labels_manual/<image_id>.txt (YOLO) olarak saklanır ve veri seti
oluşturulurken otomatik ön-etiketlerin önüne geçer.
"""
from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import pandas as pd
from PIL import Image

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, INTERIM, LABELSTUDIO, classes
from .dataset import IMAGES, load_inventory

MANUAL = DATA / "labels_manual"
MANUAL.mkdir(parents=True, exist_ok=True)

LABEL_CONFIG = """<View>
  <Header value="Kokarca etiketleme - her böceğin etrafına kutu çizin"/>
  <Image name="image" value="$image" zoom="true" zoomControl="true" rotateControl="false"/>
  <RectangleLabels name="label" toName="image" strokeWidth="2" opacity="0.6">
    <Label value="halyomorpha_halys" background="#FF8C00" hotkey="1" hint="Kahverengi kokarca"/>
    <Label value="palomena_prasina" background="#3CC83C" hotkey="2" hint="Yeşil kokarca (yerli)"/>
    <Label value="nezara_viridula" background="#00C8C8" hotkey="3" hint="Güney yeşil kokarcası"/>
    <Label value="diger_bocek" background="#C83CC8" hotkey="4" hint="Sinek, arı, uğur böceği vb."/>
  </RectangleLabels>
  <Choices name="quality" toName="image" choice="single" showInLine="true">
    <Choice value="iyi"/><Choice value="bulanik"/><Choice value="etiketlenemez"/>
  </Choices>
</View>
"""


def _image_url(image_id: str) -> str:
    # Label Studio yerel dosya sunumu: LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT = <proje>/data
    return f"/data/local-files/?d=images/{image_id}.jpg"


def _to_ls_result(boxes, w, h, model_version):
    res = []
    for i, b in enumerate(boxes):
        res.append({
            "id": f"p{i}", "from_name": "label", "to_name": "image", "type": "rectanglelabels",
            "original_width": w, "original_height": h, "image_rotation": 0,
            "value": {"x": 100 * b["x1"] / w, "y": 100 * b["y1"] / h,
                      "width": 100 * (b["x2"] - b["x1"]) / w, "height": 100 * (b["y2"] - b["y1"]) / h,
                      "rotation": 0, "rectanglelabels": [b["cls"]]},
            "score": float(b.get("score", 0.5)),
        })
    return [{"model_version": model_version, "score": float(np.mean([b.get("score", .5) for b in boxes])) if boxes else 0.0,
             "result": res}]


# --------------------------------------------------------------------------- aktif öğrenme seçimi
def select_priority(n_trap_per_cond: int = 60, seed: int = 0) -> pd.DataFrame:
    """Etiketleme önceliği: çeşitliliği en yüksek tuzak kareleri (k-means merkezlerine en yakın).

    Özellikler: küçük gri küçük resim (16x12), parlaklık, ön-etiket sayıları.
    Ardışık kareler birbirine çok benzediği için rastgele seçim yerine bu yöntem etiketleme
    emeğini en bilgilendirici görsellere harcar.
    """
    from sklearn.cluster import KMeans

    inv = load_inventory()
    pre = json.loads((INTERIM / "prelabels.json").read_text(encoding="utf-8"))
    pri = {}
    for cond in ("day", "night"):
        sub = inv[(inv.kind == "trap") & (inv.condition == cond)].reset_index(drop=True)
        feats = []
        for r in sub.itertuples():
            g = np.asarray(Image.open(IMAGES / f"{r.image_id}.jpg").convert("L").resize((16, 12)), np.float32) / 255
            bx = pre[r.image_id]["boxes"]
            nb = sum(b["cls"] != "diger_bocek" for b in bx)
            feats.append(np.r_[g.ravel(), r.brightness / 255, nb / 40, (len(bx) - nb) / 150])
        X = np.array(feats)
        km = KMeans(n_clusters=min(n_trap_per_cond, len(X)), n_init=4, random_state=seed).fit(X)
        d = km.transform(X)
        chosen = set(int(np.argmin(d[:, k])) for k in range(km.n_clusters))
        for i in chosen:
            pri[sub.image_id[i]] = 1
    out = inv[["image_id", "kind", "condition"]].copy()
    out["batch"] = [1 if (iid in pri or k in ("closeup", "web")) else 2 for iid, k in zip(out.image_id, out.kind)]
    out.to_csv(LABELSTUDIO / "labeling_batches.csv", index=False)
    print(out.groupby(["batch", "kind"]).size().to_string())
    return out


# --------------------------------------------------------------------------- model tahminleri
def predict(conf: float | None = None) -> Path:
    """Eğitilmiş modelle tüm görselleri tahmin eder -> data/interim/model_predictions.json.

    `export --source model` bu dosyayı Label Studio'ya ön-etiket olarak yükler. Klasik yöntemin
    kutu çıkaramadığı internet görselleri ve yakın çekimler için özellikle faydalıdır.
    """
    import cv2

    from .infer import engine
    eng = engine()
    out = {"_model_version": eng.det_path.stem}
    inv = load_inventory()
    for i, r in enumerate(inv.itertuples()):
        img = cv2.imread(str(IMAGES / f"{r.image_id}.jpg"))
        dets, _ = eng.detect(img, conf=conf, classify=True)
        out[r.image_id] = {"width": int(img.shape[1]), "height": int(img.shape[0]),
                           "boxes": [{"x1": d.x1, "y1": d.y1, "x2": d.x2, "y2": d.y2, "cls": d.final_class,
                                      "score": d.det_conf} for d in dets]}
        if i % 100 == 0:
            print(f"[predict] {i}/{len(inv)}")
    path = INTERIM / "model_predictions.json"
    path.write_text(json.dumps(out), encoding="utf-8")
    print("[predict] ->", path)
    return path


# --------------------------------------------------------------------------- dışa aktarım
def export(source: str = "prelabel") -> None:
    inv = load_inventory()
    if source == "model":
        pre = json.loads((INTERIM / "model_predictions.json").read_text(encoding="utf-8"))
        mv = pre.pop("_model_version", "yolo")
    else:
        pre = json.loads((INTERIM / "prelabels.json").read_text(encoding="utf-8"))
        mv = "klasik_cv_v1"
    batches_path = LABELSTUDIO / "labeling_batches.csv"
    batches = pd.read_csv(batches_path) if batches_path.exists() else select_priority()
    bmap = dict(zip(batches.image_id, batches.batch))
    tasks = {1: [], 2: []}
    for r in inv.itertuples():
        p = pre.get(r.image_id, {"width": r.width, "height": r.height, "boxes": []})
        t = {"data": {"image": _image_url(r.image_id), "image_id": r.image_id, "kind": r.kind,
                      "condition": r.condition}}
        if p["boxes"]:
            t["predictions"] = _to_ls_result(p["boxes"], p["width"], p["height"], mv)
        tasks[int(bmap.get(r.image_id, 2))].append(t)
    for b, ts in tasks.items():
        (LABELSTUDIO / f"tasks_batch{b}.json").write_text(json.dumps(ts, ensure_ascii=False), encoding="utf-8")
        print(f"[label-studio] batch{b}: {len(ts)} görev -> data/labelstudio/tasks_batch{b}.json")
    (LABELSTUDIO / "label_config.xml").write_text(LABEL_CONFIG, encoding="utf-8")
    print("[label-studio] arayüz ayarı -> data/labelstudio/label_config.xml")


# --------------------------------------------------------------------------- içe aktarım
def import_ls(path: str) -> int:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cls = classes()
    n = 0
    for task in data:
        iid = task.get("data", {}).get("image_id")
        if not iid:
            img = unquote(task.get("data", {}).get("image", ""))
            iid = Path(img.split("d=")[-1]).stem
        anns = [a for a in task.get("annotations", []) if not a.get("was_cancelled")]
        if not anns:
            continue
        ann = max(anns, key=lambda a: a.get("updated_at") or a.get("created_at") or "")
        lines, skip = [], False
        for r in ann.get("result", []):
            if r.get("type") == "choices" and "etiketlenemez" in r["value"].get("choices", []):
                skip = True
            if r.get("type") != "rectanglelabels":
                continue
            v = r["value"]
            lab = v["rectanglelabels"][0]
            if lab not in cls:
                continue
            xc = (v["x"] + v["width"] / 2) / 100
            yc = (v["y"] + v["height"] / 2) / 100
            lines.append(f"{cls.index(lab)} {xc:.6f} {yc:.6f} {v['width'] / 100:.6f} {v['height'] / 100:.6f}")
        if skip:
            (MANUAL / f"{iid}.skip").write_text("etiketlenemez", encoding="utf-8")
            continue
        (MANUAL / f"{iid}.txt").write_text("\n".join(lines), encoding="utf-8")
        n += 1
    print(f"[içe aktarım] {n} görselin elle etiketi kaydedildi -> data/labels_manual/")
    return n


def import_yolo(folder: str) -> int:
    """Roboflow ya da Label Studio 'YOLO' dışa aktarımı: labels/*.txt + classes.txt/data.yaml."""
    folder = Path(folder)
    names = None
    for cand in (folder / "classes.txt", folder / "data.yaml"):
        if cand.exists():
            if cand.suffix == ".txt":
                names = [l.strip() for l in cand.read_text(encoding="utf-8").splitlines() if l.strip()]
            else:
                import yaml
                y = yaml.safe_load(cand.read_text(encoding="utf-8"))
                names = y["names"] if isinstance(y["names"], list) else [y["names"][k] for k in sorted(y["names"])]
    cls = classes()
    remap = {i: cls.index(nm) for i, nm in enumerate(names or cls) if nm in cls}
    known = set(load_inventory().image_id)
    n = 0
    for txt in folder.rglob("*.txt"):
        if txt.name in ("classes.txt",):
            continue
        stem = txt.stem
        iid = next((k for k in known if stem == k or stem.startswith(k) or k in stem), None)
        if not iid:
            continue
        out = []
        for line in txt.read_text(encoding="utf-8").splitlines():
            p = line.split()
            if len(p) == 5 and int(p[0]) in remap:
                out.append(" ".join([str(remap[int(p[0])])] + p[1:]))
        (MANUAL / f"{iid}.txt").write_text("\n".join(out), encoding="utf-8")
        n += 1
    print(f"[içe aktarım] {n} YOLO etiket dosyası alındı")
    return n


def roboflow_package() -> Path:
    """Ön-etiketli YOLO paketi: Roboflow'a 'Upload' ile sürükle-bırak yüklenebilir."""
    pre = json.loads((INTERIM / "prelabels.json").read_text(encoding="utf-8"))
    cls = classes()
    out = LABELSTUDIO / "roboflow_upload.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("data.yaml", "names:\n" + "".join(f"  - {c}\n" for c in cls) + f"nc: {len(cls)}\n")
        for iid, p in pre.items():
            z.write(IMAGES / f"{iid}.jpg", f"train/images/{iid}.jpg")
            w, h = p["width"], p["height"]
            lines = [f"{cls.index(b['cls'])} {(b['x1'] + b['x2']) / 2 / w:.6f} {(b['y1'] + b['y2']) / 2 / h:.6f} "
                     f"{(b['x2'] - b['x1']) / w:.6f} {(b['y2'] - b['y1']) / h:.6f}" for b in p["boxes"]]
            z.writestr(f"train/labels/{iid}.txt", "\n".join(lines))
    print(f"[roboflow] {out}")
    return out


def status() -> dict:
    inv = load_inventory()
    done = {p.stem for p in MANUAL.glob("*.txt")}
    s = inv.assign(manual=inv.image_id.isin(done)).groupby(["kind", "condition"]).manual.agg(["sum", "count"])
    print(s.to_string())
    return {"manual": len(done), "total": len(inv)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "predict", "select", "import", "import-yolo", "roboflow", "status"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--source", default="prelabel", choices=["prelabel", "model"])
    a = ap.parse_args()
    if a.cmd == "export":
        export(a.source)
    elif a.cmd == "predict":
        predict()
    elif a.cmd == "select":
        select_priority()
    elif a.cmd == "import":
        import_ls(a.path)
    elif a.cmd == "import-yolo":
        import_yolo(a.path)
    elif a.cmd == "roboflow":
        roboflow_package()
    else:
        status()


if __name__ == "__main__":
    main()
