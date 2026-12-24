"""Rapor için analizler ve görseller.

  python -m kokarca.analysis dataset     # veri seti istatistikleri ve örnek ön-etiketler
  python -m kokarca.analysis compare     # model karşılaştırma grafikleri (detection_results.csv)
  python -m kokarca.analysis daynight    # gece/gündüz çapraz başarı matrisi
  python -m kokarca.analysis baseline    # klasik CV vs YOLO (yalnızca ELLE etiketli test görselleri)
  python -m kokarca.analysis sahi        # SAHI dilimli çıkarım vs tam görüntü
  python -m kokarca.analysis cam         # EigenCAM açıklanabilirlik ısı haritaları
  python -m kokarca.analysis edge        # ONNX dışa aktarım + CPU/GPU hız ölçümü (Raspberry Pi senaryosu)
  python -m kokarca.analysis samples     # test görsellerinde tahmin örnekleri
  python -m kokarca.analysis all
"""
from __future__ import annotations

import json
import sys
import time

import cv2
import numpy as np
import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import FIGURES, INTERIM, META, MODELS, OUTPUTS, YOLO, cfg, class_tr, classes
from .dataset import IMAGES, load_inventory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 160, "axes.spines.top": False, "axes.spines.right": False,
                     "font.size": 10})
PAL = ["#2a6f97", "#e07a1f", "#3d9a50", "#b5403b", "#7b5ea7", "#8c6d31", "#5f6b73"]


def _test_paths(name="test.txt"):
    return [p for p in (YOLO / "all" / name).read_text(encoding="utf-8").splitlines() if p]


def _gt(path: str) -> np.ndarray:
    from .yolo_data import LABELS
    import pathlib
    lp = LABELS / (pathlib.Path(path).stem + ".txt")
    if not lp.exists() or not lp.read_text().strip():
        return np.zeros((0, 5))
    return np.loadtxt(lp, ndmin=2)


def _iou(a, b):
    x1, y1 = np.maximum(a[:, None, 0], b[None, :, 0]), np.maximum(a[:, None, 1], b[None, :, 1])
    x2, y2 = np.minimum(a[:, None, 2], b[None, :, 2]), np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    bb = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (aa[:, None] + bb[None, :] - inter + 1e-9)


def match_prf(pred: np.ndarray, gt: np.ndarray, thr: float = 0.5):
    """Açgözlü IoU eşlemesi -> TP, FP, FN (sınıftan bağımsız ya da tek sınıf için)."""
    if len(pred) == 0 or len(gt) == 0:
        return 0, len(pred), len(gt)
    iou = _iou(pred, gt)
    tp, used = 0, set()
    for i in np.argsort(-iou.max(1)):
        j = int(np.argmax(iou[i]))
        if iou[i, j] >= thr and j not in used:
            used.add(j)
            tp += 1
    return tp, len(pred) - tp, len(gt) - tp


def _xywhn_to_xyxy(g, w, h):
    return np.stack([(g[:, 1] - g[:, 3] / 2) * w, (g[:, 2] - g[:, 4] / 2) * h,
                     (g[:, 1] + g[:, 3] / 2) * w, (g[:, 2] + g[:, 4] / 2) * h], 1) if len(g) else np.zeros((0, 4))


# --------------------------------------------------------------------------- veri seti
def dataset_figs() -> None:
    inv = load_inventory()
    pre = json.loads((INTERIM / "prelabels.json").read_text(encoding="utf-8"))
    rows = []
    for iid, p in pre.items():
        kind = inv.loc[inv.image_id == iid, "kind"].iloc[0]
        cond = inv.loc[inv.image_id == iid, "condition"].iloc[0]
        for b in p["boxes"]:
            rows.append({"image_id": iid, "kind": kind, "condition": cond, "cls": b["cls"],
                         "w": b["x2"] - b["x1"], "h": b["y2"] - b["y1"]})
    bx = pd.DataFrame(rows)
    fig, axs = plt.subplots(1, 3, figsize=(14, 4))
    c = inv.groupby(["kind", "condition"]).size()
    labels = {"trap": "Tuzak", "closeup": "Yakın çekim", "web": "İnternet", "day": "gündüz", "night": "gece",
              "indoor": "iç mekân", "mixed": "karışık"}
    axs[0].bar([f"{labels[a]}\n{labels[b]}" for a, b in c.index], c.values, color=PAL[:len(c)])
    for i, v in enumerate(c.values):
        axs[0].text(i, v + 5, str(v), ha="center")
    axs[0].set_title("Görsel sayısı (kaynak / koşul)")
    per = bx[bx.kind == "trap"].groupby(["image_id", "condition", "cls"]).size().unstack(fill_value=0)
    for k, cond in enumerate(("day", "night")):
        sub = per.xs(cond, level="condition")
        axs[1].hist(sub.get("halyomorpha_halys", 0), bins=30, alpha=0.6, color=PAL[k], label=labels[cond])
    axs[1].set_title("Görüntü başına kokarca (ön-etiket)")
    axs[1].legend(frameon=False)
    axs[1].set_xlabel("adet")
    t = bx[bx.kind == "trap"]
    for k, cl in enumerate(("halyomorpha_halys", "diger_bocek")):
        s = t[t.cls == cl]
        axs[2].scatter(s.w, s.h, s=3, alpha=0.25, color=PAL[k + 1], label=class_tr(cl))
    axs[2].set_xscale("log")
    axs[2].set_yscale("log")
    axs[2].set_xlabel("kutu genişliği (px)")
    axs[2].set_ylabel("kutu yüksekliği (px)")
    axs[2].set_title("Nesne boyutları (1600×1200 görüntüde)")
    axs[2].legend(frameon=False, markerscale=4)
    fig.tight_layout()
    fig.savefig(FIGURES / "dataset_overview.png")
    plt.close(fig)

    from .prelabel import draw
    tiles = []
    for iid in ["trap_day_0006", "trap_night_0006", "trap_day_0121", "trap_night_0151"]:
        im = cv2.imread(str(IMAGES / f"{iid}.jpg"))
        tiles.append(cv2.resize(draw(im, pre[iid]["boxes"]), (800, 600)))
    grid = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])])
    cv2.imwrite(str(FIGURES / "prelabel_examples.jpg"), grid, [cv2.IMWRITE_JPEG_QUALITY, 88])
    stats = {"images": len(inv), "trap_boxes": int((bx.kind == "trap").sum()),
             "per_class": bx.groupby("cls").size().to_dict(),
             "median_halys_box_px": float(t[t.cls == "halyomorpha_halys"][["w", "h"]].max(1).median()),
             "median_other_box_px": float(t[t.cls == "diger_bocek"][["w", "h"]].max(1).median())}
    (OUTPUTS / "dataset_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("[veri]", stats)


# --------------------------------------------------------------------------- model karşılaştırma
def compare_figs() -> None:
    df = pd.read_csv(OUTPUTS / "detection_results.csv")
    a = df[(df.test == "test_all") & df.model.str.endswith("_all")].copy()
    if a.empty:
        print("[karşılaştırma] sonuç yok")
        return
    a["ad"] = a.model.str.replace("_all", "").str.replace("yolo", "YOLO").str.replace("YOLOv", "YOLOv").str.replace("rtdetr_l", "RT-DETR-L")
    a = a.sort_values("mAP50_95")
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.2))
    axs[0].barh(a.ad, a.mAP50, color=PAL[0], label="mAP@0.5")
    axs[0].barh(a.ad, a.mAP50_95, color=PAL[1], label="mAP@0.5:0.95")
    for y, (m1, m2) in enumerate(zip(a.mAP50, a.mAP50_95)):
        axs[0].text(m1 + 0.005, y, f"{m1:.3f}", va="center", fontsize=8)
        axs[0].text(m2 - 0.005, y, f"{m2:.3f}", va="center", ha="right", fontsize=8, color="white")
    axs[0].set_xlim(0, 1)
    axs[0].legend(frameon=False, loc="lower right")
    axs[0].set_title("Test kümesi doğruluğu")
    if "ms_per_image" in a:
        axs[1].scatter(a.ms_per_image, a.mAP50_95, s=a.params_M * 12, color=PAL[2], alpha=0.7)
        for r in a.itertuples():
            axs[1].annotate(r.ad, (r.ms_per_image, r.mAP50_95), textcoords="offset points", xytext=(6, 4), fontsize=8)
        axs[1].set_xlabel("görüntü başına süre (ms, RTX 4050)")
        axs[1].set_ylabel("mAP@0.5:0.95")
        axs[1].set_title("Hız – doğruluk (balon = parametre sayısı)")
    if "count_mae" in a:
        axs[2].bar(a.ad, a.count_mae, color=PAL[3])
        for i, v in enumerate(a.count_mae):
            axs[2].text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=8)
        axs[2].set_title("H. halys sayım hatası (MAE, adet/görüntü)")
        axs[2].tick_params(axis="x", rotation=20)
    fig.tight_layout()
    fig.savefig(FIGURES / "model_comparison.png")
    plt.close(fig)
    # sayım dağılım grafiği (en iyi model)
    best = a.sort_values("mAP50_95").model.iloc[-1]
    cp = OUTPUTS / "counts" / f"{best}_test_all.json"
    if cp.exists():
        c = json.loads(cp.read_text())
        fig, ax = plt.subplots(figsize=(5, 5))
        g, p = np.array(c["gt_counts"]), np.array(c["pred_counts"])
        ax.scatter(g, p, color=PAL[0], alpha=0.7)
        mx = max(g.max(), p.max()) + 2
        ax.plot([0, mx], [0, mx], "--", color="gray")
        ax.set_xlabel("etiketteki H. halys sayısı")
        ax.set_ylabel("modelin saydığı")
        ax.set_title(f"Sayım uyumu – {best}\nMAE={c['count_mae']:.2f}, r={c['count_r']:.3f}")
        fig.tight_layout()
        fig.savefig(FIGURES / "count_scatter.png")
        plt.close(fig)
    (OUTPUTS / "best_model.txt").write_text(best, encoding="utf-8")
    print("[karşılaştırma] en iyi:", best)


def daynight_fig() -> None:
    df = pd.read_csv(OUTPUTS / "detection_results.csv")
    models = [m for m in ("yolo11s_day", "yolo11s_night", "yolo11s_all") if m in set(df.model)]
    if not models:
        return
    M = np.full((len(models), 2), np.nan)
    for i, m in enumerate(models):
        for j, t in enumerate(("test_day", "test_night")):
            r = df[(df.model == m) & (df.test == t)]
            if len(r):
                M[i, j] = r.mAP50_95.iloc[0]
    fig, ax = plt.subplots(figsize=(5.5, 3.6))
    im = ax.imshow(M, cmap="Blues", vmin=np.nanmin(M) - 0.05, vmax=np.nanmax(M) + 0.02)
    names = {"yolo11s_day": "Sadece gündüz ile eğitilen", "yolo11s_night": "Sadece gece ile eğitilen",
             "yolo11s_all": "Tümü ile eğitilen"}
    ax.set_yticks(range(len(models)), [names[m] for m in models])
    ax.set_xticks([0, 1], ["Gündüz testi", "Gece testi"])
    for i in range(M.shape[0]):
        for j in range(2):
            ax.text(j, i, f"{M[i, j]:.3f}", ha="center", va="center", color="black")
    ax.set_title("Gece/gündüz çapraz başarı (mAP@0.5:0.95)")
    fig.colorbar(im, ax=ax, fraction=0.04)
    fig.tight_layout()
    fig.savefig(FIGURES / "daynight_matrix.png")
    plt.close(fig)
    pd.DataFrame(M, index=models, columns=["test_day", "test_night"]).to_csv(OUTPUTS / "daynight_matrix.csv")


# --------------------------------------------------------------------------- klasik vs YOLO
def baseline() -> dict:
    """Yalnızca elle etiketlenmiş test görsellerinde anlamlıdır (ön-etiket klasik yöntemin kendisidir)."""
    from .infer import engine
    from .prelabel import detect as cv_detect
    split = pd.read_csv(META / "split.csv")
    man = split[(split.label_source == "manual") & (split.split == "test") & (split.kind == "trap")]
    if len(man) < 5:
        msg = {"status": "bekliyor", "reason": f"elle etiketli test görseli {len(man)} (en az 5 gerekli)"}
        (OUTPUTS / "baseline_results.json").write_text(json.dumps(msg, ensure_ascii=False), encoding="utf-8")
        print("[baseline]", msg)
        return msg
    eng = engine()
    res = {"classical": [0, 0, 0], "yolo": [0, 0, 0]}
    for iid in man.image_id:
        im = cv2.imread(str(IMAGES / f"{iid}.jpg"))
        h, w = im.shape[:2]
        g = _gt(str(IMAGES / f"{iid}.jpg"))
        g = _xywhn_to_xyxy(g[g[:, 0] == 0], w, h) if len(g) else np.zeros((0, 4))
        cvb = np.array([[b.x1, b.y1, b.x2, b.y2] for b in cv_detect(im) if b.cls == "halyomorpha_halys"]).reshape(-1, 4)
        dets, _ = eng.detect(im, classify=False)
        yb = np.array([[d.x1, d.y1, d.x2, d.y2] for d in dets if d.det_class == "halyomorpha_halys"]).reshape(-1, 4)
        for k, pb in (("classical", cvb), ("yolo", yb)):
            tp, fp, fn = match_prf(pb, g)
            res[k] = [res[k][0] + tp, res[k][1] + fp, res[k][2] + fn]
    out = {}
    for k, (tp, fp, fn) in res.items():
        p, r = tp / max(1, tp + fp), tp / max(1, tp + fn)
        out[k] = {"precision": p, "recall": r, "f1": 2 * p * r / max(1e-9, p + r), "tp": tp, "fp": fp, "fn": fn}
    out["n_images"] = len(man)
    (OUTPUTS / "baseline_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("[baseline]", out)
    return out


# --------------------------------------------------------------------------- SAHI
def sahi_eval(limit: int = 40) -> dict:
    from .infer import engine
    eng = engine()
    paths = _test_paths()[:limit]
    acc = {"tam": [0, 0, 0, []], "sahi": [0, 0, 0, []]}
    for p in paths:
        im = cv2.imread(p)
        h, w = im.shape[:2]
        g = _gt(p)
        gx = _xywhn_to_xyxy(g, w, h)
        small_gt = gx[(gx[:, 2] - gx[:, 0]).clip(0) < 40] if len(gx) else gx  # küçük nesneler (sinek vb.)
        for k, use in (("tam", False), ("sahi", True)):
            dets, info = eng.detect(im, sahi=use, classify=False)
            pb = np.array([[d.x1, d.y1, d.x2, d.y2] for d in dets]).reshape(-1, 4)
            tp, fp, fn = match_prf(pb, gx)
            tps, _, fns = match_prf(pb, small_gt)
            acc[k][0] += tp
            acc[k][1] += fp
            acc[k][2] += fn
            acc[k][3].append((tps, fns, info["det_ms"]))
    out = {}
    for k, (tp, fp, fn, sm) in acc.items():
        stp, sfn = sum(s[0] for s in sm), sum(s[1] for s in sm)
        out[k] = {"precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn),
                  "small_object_recall": stp / max(1, stp + sfn), "ms_per_image": float(np.median([s[2] for s in sm]))}
    out["n_images"] = len(paths)
    (OUTPUTS / "sahi_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("[sahi]", out)
    return out


# --------------------------------------------------------------------------- EigenCAM
def eigencam(img_bgr: np.ndarray, det_path=None, layer_idx: int | None = None) -> np.ndarray:
    """EigenCAM: seçilen katman aktivasyonlarının ilk temel bileşeni (gradyan gerektirmez).
    YOLO gibi tek aşamalı dedektörlerde sınıf-bağımsız 'model nereye bakıyor' haritası verir."""
    import torch
    from ultralytics import YOLO
    from .infer import _find, DEFAULT_DET
    det_path = det_path or _find(DEFAULT_DET)
    y = YOLO(str(det_path))
    net = y.model.eval()
    imgsz = 1024
    h0, w0 = img_bgr.shape[:2]
    x = cv2.resize(img_bgr, (imgsz, int(imgsz * h0 / w0) // 32 * 32))[:, :, ::-1].copy()
    t = torch.from_numpy(x).permute(2, 0, 1).float().unsqueeze(0) / 255
    dev = next(net.parameters()).device
    t = t.to(dev).to(next(net.parameters()).dtype)
    feats = {}
    layers = net.model
    idxs = [layer_idx] if layer_idx is not None else [len(layers) - 5, len(layers) - 8]  # boyun (neck) katmanları
    hooks = [layers[i].register_forward_hook(lambda m, inp, out, i=i: feats.__setitem__(i, out)) for i in idxs]
    with torch.no_grad():
        net(t)
    for hk in hooks:
        hk.remove()
    cams = []
    for i in idxs:
        a = feats[i][0].float()                       # C x H x W
        C, H, W = a.shape
        A = a.reshape(C, -1).T                        # HW x C
        A = A - A.mean(0)
        _, _, V = torch.linalg.svd(A, full_matrices=False)
        cam = (A @ V[0]).reshape(H, W)
        if cam.mean() < 0:                            # işaret belirsizliği
            cam = -cam
        cam = cam.clamp(min=0).cpu().numpy()
        cams.append(cv2.resize(cam, (w0, h0)))
    cam = np.mean([(c - c.min()) / (c.max() - c.min() + 1e-9) for c in cams], 0)
    heat = cv2.applyColorMap((cam * 255).astype(np.uint8), cv2.COLORMAP_JET)
    return cv2.addWeighted(img_bgr, 0.55, heat, 0.45, 0)


def cam_figs() -> None:
    tiles = []
    for p in _test_paths("test_day.txt")[:2] + _test_paths("test_night.txt")[:2]:
        im = cv2.imread(p)
        tiles.append(cv2.resize(np.hstack([im, eigencam(im)]), (1200, 450)))
    cv2.imwrite(str(FIGURES / "eigencam.jpg"), np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print("[cam] outputs/figures/eigencam.jpg")


# --------------------------------------------------------------------------- uç cihaz
def edge_bench(models=("yolo11n_all", "yolo11s_all"), n: int = 20) -> pd.DataFrame:
    import onnxruntime as ort
    from ultralytics import YOLO as UYOLO   # YOLO adı burada veri klasörü sabitiyle çakışıyordu
    paths = _test_paths()[:n]
    rows = []
    for nm in models:
        mp = MODELS / f"{nm}.pt"
        if not mp.exists():
            continue
        for imgsz in (640, 1024):
            onnx_path = MODELS / f"{nm}_{imgsz}.onnx"
            if not onnx_path.exists():
                out = UYOLO(str(mp)).export(format="onnx", imgsz=imgsz, simplify=True, dynamic=False, opset=17, device="cpu")
                import shutil
                shutil.move(out, onnx_path)
            sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
            so = sess.get_inputs()[0]
            ts = []
            for p in paths:
                im = cv2.resize(cv2.imread(p), (imgsz, imgsz))[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255
                t0 = time.perf_counter()
                sess.run(None, {so.name: im})
                ts.append(time.perf_counter() - t0)
            # ONNX modeli Ultralytics ile değerlendir (doğruluk kaybı var mı?)
            m = UYOLO(str(onnx_path), task="detect")
            tmp = YOLO / "all" / "_eval_test_all.yaml"
            r = m.val(data=str(tmp), split="val", imgsz=imgsz, batch=1, device="cpu", verbose=False, plots=False,
                      project=str(OUTPUTS / "edge_eval"), name=f"{nm}_{imgsz}", exist_ok=True) if tmp.exists() else None
            rows.append({"model": nm, "imgsz": imgsz, "format": "ONNX (CPU)", "size_MB": onnx_path.stat().st_size / 1e6,
                         "cpu_ms": float(np.median(ts[1:]) * 1000), "fps_cpu": 1 / float(np.median(ts[1:])),
                         "mAP50": r.box.map50 if r else None, "mAP50_95": r.box.map if r else None})
            print("[edge]", rows[-1])
    df = pd.DataFrame(rows)
    df.to_csv(OUTPUTS / "edge_benchmark.csv", index=False)
    return df


# --------------------------------------------------------------------------- örnek tahminler
def samples() -> None:
    from .infer import draw, engine
    eng = engine()
    tiles = []
    for p in _test_paths("test_day.txt")[:2] + _test_paths("test_night.txt")[:2]:
        im = cv2.imread(p)
        dets, _ = eng.detect(im)
        tiles.append(cv2.resize(draw(im, dets), (800, 600)))
    cv2.imwrite(str(FIGURES / "test_predictions.jpg"), np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])]),
                [cv2.IMWRITE_JPEG_QUALITY, 88])


def classifier_fig() -> None:
    p = OUTPUTS / "classifier_results.json"
    if not p.exists():
        return
    r = json.loads(p.read_text())
    cm = np.array(r["confusion"])
    lab = [class_tr(c).split(" (")[0] for c in r["labels"]]
    fig, ax = plt.subplots(figsize=(6, 5))
    cmn = cm / cm.sum(1, keepdims=True).clip(1)
    ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(lab)):
        for j in range(len(lab)):
            ax.text(j, i, f"{cm[i, j]}\n{cmn[i, j]:.0%}", ha="center", va="center", fontsize=8,
                    color="white" if cmn[i, j] > 0.6 else "black")
    ax.set_xticks(range(len(lab)), lab, rotation=25, ha="right")
    ax.set_yticks(range(len(lab)), lab)
    ax.set_xlabel("tahmin")
    ax.set_ylabel("gerçek")
    acc = r["report"].get("accuracy", float("nan"))
    ax.set_title(f"Tür sınıflandırıcı karışıklık matrisi (doğruluk {acc:.1%})")
    fig.tight_layout()
    fig.savefig(FIGURES / "classifier_confusion.png")
    plt.close(fig)


def run(what: str) -> None:
    steps = {"dataset": dataset_figs, "compare": compare_figs, "daynight": daynight_fig, "baseline": baseline,
             "sahi": sahi_eval, "cam": cam_figs, "edge": edge_bench, "samples": samples, "classifier": classifier_fig}
    for k, f in steps.items():
        if what in (k, "all"):
            try:
                f()
            except Exception as e:  # noqa: BLE001
                print(f"[{k}] hata: {e}")
                if what != "all":
                    raise


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "all")
