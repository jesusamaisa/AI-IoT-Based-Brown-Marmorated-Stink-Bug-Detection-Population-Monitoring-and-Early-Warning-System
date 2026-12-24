"""Tespit modeli eğitimi, karşılaştırma ve değerlendirme.

  python -m kokarca.train one --model yolo11s.pt --data all --name yolo11s_all
  python -m kokarca.train compare            # YOLOv8n/s, YOLO11n/s, RT-DETR-l karşılaştırması
  python -m kokarca.train daynight           # gece/gündüz uzman modelleri
  python -m kokarca.train evaluate           # tüm modelleri test kümesinde değerlendir -> outputs/
  python -m kokarca.train all                # hepsi sırayla (GPU kuyruğu)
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

from .config import MODELS, OUTPUTS, RUNS, YOLO, cfg, classes

COMPARE = [
    # (ad, ağırlık, sınıf)  -- ağırlıklar COCO ön-eğitimli (transfer learning)
    # İlk sıradaki model uygulamanın varsayılan modelidir, bu yüzden önce o eğitilir.
    ("yolo11s", "yolo11s.pt", "YOLO"),
    ("yolo11n", "yolo11n.pt", "YOLO"),
    ("yolov8s", "yolov8s.pt", "YOLO"),
    ("yolov8n", "yolov8n.pt", "YOLO"),
    ("rtdetr_l", "rtdetr-l.pt", "RTDETR"),
]
BEST_DEFAULT = "yolo11s_all"


def _model(weights: str, kind: str = "YOLO"):
    from ultralytics import RTDETR, YOLO as Y
    return RTDETR(weights) if kind == "RTDETR" else Y(weights)


def train_one(weights: str, data: str, name: str, kind: str = "YOLO", epochs: int | None = None,
              imgsz: int | None = None, batch: int | None = None, patience: int = 15) -> Path:
    t = cfg()["training"]
    m = _model(weights, kind)
    epochs = epochs or t["epochs"]
    imgsz = imgsz or t["imgsz"]
    batch = batch or (2 if kind == "RTDETR" else t["batch"])
    t0 = time.time()
    m.train(data=str(YOLO / data / "data.yaml"), epochs=epochs, imgsz=imgsz, batch=batch,
            device=t["device"], workers=t["workers"], project=str(RUNS / "detect"), name=name,
            exist_ok=True, patience=patience, seed=0, deterministic=False, plots=True,
            close_mosaic=10, amp=True, cache=False, verbose=False,
            # tuzak görüntüsü sabit kamera: yatay çevirme + renk oynatma yararlı, dikey de anlamlı
            fliplr=0.5, flipud=0.3, hsv_h=0.02, hsv_s=0.5, hsv_v=0.4, degrees=5.0, scale=0.4)
    best = RUNS / "detect" / name / "weights" / "best.pt"
    MODELS.mkdir(exist_ok=True)
    shutil.copy2(best, MODELS / f"{name}.pt")
    meta = {"name": name, "weights": weights, "data": data, "epochs": epochs, "imgsz": imgsz,
            "batch": batch, "train_minutes": round((time.time() - t0) / 60, 1), "kind": kind}
    (MODELS / f"{name}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[eğitim] {name} bitti: {meta['train_minutes']} dk")
    return MODELS / f"{name}.pt"


def compare(epochs: int | None = None) -> None:
    for nm, w, kind in COMPARE:
        if (MODELS / f"{nm}_all.pt").exists():
            print(f"[atla] {nm}_all zaten var")
            continue
        try:
            ep = epochs or cfg()["training"]["epochs"]
            train_one(w, "all", f"{nm}_all", kind, epochs=min(ep, 25) if kind == "RTDETR" else ep)
        except Exception as e:  # noqa: BLE001  (ör. RT-DETR bellek yetmezliği)
            print(f"[hata] {nm}: {e}")


def daynight(epochs: int | None = None) -> None:
    for cond in ("day", "night"):
        nm = f"yolo11s_{cond}"
        if not (MODELS / f"{nm}.pt").exists():
            train_one("yolo11s.pt", cond, nm, epochs=epochs)


# --------------------------------------------------------------------------- değerlendirme
def _load_gt(img_path: str) -> np.ndarray:
    lp = Path(img_path.replace("/images/", "/labels/")).with_suffix(".txt")
    if not lp.exists():
        return np.zeros((0, 5))
    a = np.loadtxt(lp, ndmin=2)
    return a if a.size else np.zeros((0, 5))


def count_errors(model_path: Path, list_file: Path, conf: float = 0.25, imgsz: int = 1024) -> dict:
    """Görüntü başına H. halys sayım hatası (asıl uygulama hedefi: tuzaktaki sayı)."""
    from ultralytics import YOLO as Y, RTDETR
    meta = json.loads(model_path.with_suffix(".json").read_text()) if model_path.with_suffix(".json").exists() else {}
    m = RTDETR(str(model_path)) if meta.get("kind") == "RTDETR" else Y(str(model_path))
    paths = [p for p in list_file.read_text(encoding="utf-8").splitlines() if p]
    errs, rel, gts, prs = [], [], [], []
    t_inf = []
    for p in paths:
        gt = _load_gt(p)
        n_gt = int((gt[:, 0] == 0).sum()) if len(gt) else 0
        t0 = time.perf_counter()
        r = m.predict(p, conf=conf, imgsz=meta.get("imgsz", imgsz), verbose=False, device=cfg()["training"]["device"])[0]
        t_inf.append(time.perf_counter() - t0)
        n_pr = int((r.boxes.cls.cpu().numpy() == 0).sum())
        errs.append(abs(n_pr - n_gt))
        gts.append(n_gt)
        prs.append(n_pr)
        rel.append(abs(n_pr - n_gt) / max(1, n_gt))
    gts, prs = np.array(gts), np.array(prs)
    return {"count_mae": float(np.mean(errs)), "count_rmse": float(np.sqrt(np.mean(np.square(gts - prs)))),
            "count_mape": float(np.mean(rel) * 100), "count_r": float(np.corrcoef(gts, prs)[0, 1]) if len(gts) > 2 else float("nan"),
            "ms_per_image": float(np.median(t_inf[1:]) * 1000) if len(t_inf) > 1 else float("nan"),
            "gt_counts": gts.tolist(), "pred_counts": prs.tolist()}


def evaluate(models: list[str] | None = None) -> pd.DataFrame:
    from ultralytics import YOLO as Y, RTDETR
    cls = classes()
    rows = []
    names = models or sorted(p.stem for p in MODELS.glob("*.pt") if not p.stem.startswith("cls_"))
    tests = {"test_all": YOLO / "all" / "test.txt", "test_day": YOLO / "all" / "test_day.txt",
             "test_night": YOLO / "all" / "test_night.txt"}
    for nm in names:
        mp = MODELS / f"{nm}.pt"
        meta = json.loads(mp.with_suffix(".json").read_text()) if mp.with_suffix(".json").exists() else {}
        for tname, tfile in tests.items():
            if not tfile.exists() or not tfile.read_text().strip():
                continue
            # geçici data.yaml: test listesini 'val' olarak ver
            tmp = YOLO / "all" / f"_eval_{tname}.yaml"
            tmp.write_text(f"path: {(YOLO / 'all').as_posix()}\ntrain: train.txt\nval: {tfile.name}\n"
                           f"nc: {len(cls)}\nnames: {cls}\n", encoding="utf-8")
            m = RTDETR(str(mp)) if meta.get("kind") == "RTDETR" else Y(str(mp))
            r = m.val(data=str(tmp), split="val", imgsz=meta.get("imgsz", 1024), batch=4, conf=0.001,
                      iou=0.6, device=cfg()["training"]["device"], verbose=False, plots=False,
                      project=str(RUNS / "eval"), name=f"{nm}_{tname}", exist_ok=True)
            row = {"model": nm, "test": tname, "mAP50": r.box.map50, "mAP50_95": r.box.map,
                   "precision": r.box.mp, "recall": r.box.mr,
                   "params_M": sum(p.numel() for p in m.model.parameters()) / 1e6,
                   "train_minutes": meta.get("train_minutes")}
            # sınıf bazında AP50
            for ci, ap in zip(r.box.ap_class_index, r.box.ap50):
                row[f"AP50_{cls[int(ci)]}"] = float(ap)
            if tname == "test_all" or nm.endswith(("_day", "_night")):
                ce = count_errors(mp, tfile)
                row.update({k: v for k, v in ce.items() if not k.endswith("_counts")})
                (OUTPUTS / "counts").mkdir(exist_ok=True)
                (OUTPUTS / "counts" / f"{nm}_{tname}.json").write_text(json.dumps(ce), encoding="utf-8")
            rows.append(row)
            print(f"[değerlendirme] {nm:14s} {tname:10s} mAP50={row['mAP50']:.3f} mAP50-95={row['mAP50_95']:.3f}")
    df = pd.DataFrame(rows)
    df.to_csv(OUTPUTS / "detection_results.csv", index=False)
    return df


def main():
    import sys
    if len(sys.argv) == 1:  # VS Code ▷ ile komutsuz çalıştırıldı: eğitim başlatma, yol göster
        print("Kokarca eğitim aracı: bir komut verin (hiçbiri kendiliğinden başlamaz).\n"
              "  evaluate  -> eğitilmiş modelleri test kümesinde değerlendirir (eğitim yok)\n"
              "  one       -> tek model eğitir, ör.: one --model yolo11s.pt --data all --name deneme\n"
              "  compare   -> 5 mimariyi eğitip karşılaştırır (GPU'da saatler sürer)\n"
              "  daynight  -> gece/gündüz uzman modellerini eğitir\n"
              "  all       -> hepsi sırayla\n\n"
              "VS Code: Çalıştır ve Hata Ayıkla (F5) menüsünden\n"
              "  'Kokarca: modelleri değerlendir' ya da 'Kokarca: açık modülü çalıştır' seçin\n"
              "  (ikincisi komutu sorar). Terminalden: python -m kokarca.train evaluate")
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["one", "compare", "daynight", "evaluate", "all"])
    ap.add_argument("--model", default="yolo11s.pt")
    ap.add_argument("--data", default="all")
    ap.add_argument("--name")
    ap.add_argument("--epochs", type=int)
    ap.add_argument("--imgsz", type=int)
    ap.add_argument("--batch", type=int)
    a = ap.parse_args()
    if a.cmd == "one":
        kind = "RTDETR" if "rtdetr" in a.model else "YOLO"
        train_one(a.model, a.data, a.name or Path(a.model).stem + "_" + a.data, kind, a.epochs, a.imgsz, a.batch)
    elif a.cmd == "compare":
        compare(a.epochs)
    elif a.cmd == "daynight":
        daynight(a.epochs)
    elif a.cmd == "evaluate":
        evaluate()
    else:
        compare(a.epochs)
        daynight(a.epochs)
        evaluate()


if __name__ == "__main__":
    main()
