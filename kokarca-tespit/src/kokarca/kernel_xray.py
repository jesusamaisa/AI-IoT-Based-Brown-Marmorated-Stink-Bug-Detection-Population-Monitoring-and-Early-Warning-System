"""Fındık içi kokarca hasarı (cimiciato) denemesi: röntgen kesitlerinden sağlam / hasarlı ayrımı.

Veri: Mele ve ark. 2025, "X-ray images of hazelnut kernels", Mendeley Data, doi:10.17632/3wvvr7rz57.1 (CC BY 4.0).
Arşiv 3 GB ve yalnızca 18 fındık içi içerir (10 sağlam, 8 hasarlı; her biri 962 birbirine çok benzeyen kesit).
Bu yüzden arşivin tamamı değil, fındık başına 40 kesit parça parça okunur ve 256 piksele küçültülür.

  python -m kokarca.kernel_xray fetch
  python -m kokarca.kernel_xray evaluate     # outputs/kernel_xray.json

Ölçüm fındık bazındadır: bir fındığın hiçbir kesiti hem eğitimde hem testte bulunmaz.
Deney amaçlıdır; laboratuvar röntgeni gerektirir, telefon fotoğrafıyla çalışmaz.
"""
from __future__ import annotations

import argparse
import io
import json
import zipfile
from pathlib import Path

import cv2
import numpy as np

if __package__ in (None, ""):
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import EXTERNAL, OUTPUTS

URL = ("https://data.mendeley.com/public-files/datasets/3wvvr7rz57/files/"
       "b0cdf0a6-4636-43ea-b44d-f6e1e2299bed/file_downloaded")
OUT = EXTERNAL / "hazelnut_xray"


class _Remote(io.RawIOBase):
    """Uzak dosyayı HTTP Range ile okur; zip'in yalnızca gereken parçaları iner."""

    def __init__(self, url: str):
        import requests
        self.s, self.p = requests.Session(), 0
        r = self.s.get(url, headers={"Range": "bytes=0-0"}, stream=True, timeout=60)
        r.raise_for_status()
        self.url, self.n = r.url, int(r.headers["Content-Range"].split("/")[1])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.p

    def seek(self, off, whence=0):
        self.p = (0, self.p, self.n)[whence] + off
        return self.p

    def readinto(self, b):
        if self.p >= self.n:
            return 0
        r = self.s.get(self.url, headers={"Range": f"bytes={self.p}-{min(self.n, self.p + len(b)) - 1}"}, timeout=60)
        r.raise_for_status()
        b[:len(r.content)] = r.content
        self.p += len(r.content)
        return len(r.content)


def fetch(per_kernel: int = 40, workers: int = 6) -> None:
    from collections import defaultdict
    from concurrent.futures import ThreadPoolExecutor
    z = zipfile.ZipFile(io.BufferedReader(_Remote(URL), 1 << 20))
    groups = defaultdict(list)
    for i in z.infolist():
        if i.filename.lower().endswith(".png"):
            groups[tuple(i.filename.split("/")[:2])].append(i.filename)
    todo = []
    for (cls, k), names in sorted(groups.items()):
        names.sort()
        todo += [(cls, k, names[int(j)]) for j in np.linspace(0, len(names) - 1, per_kernel)]

    def job(part):
        zz = zipfile.ZipFile(io.BufferedReader(_Remote(URL), 1 << 18))
        for cls, k, name in part:
            dst = OUT / cls / k / Path(name).name
            if dst.exists():
                continue
            im = cv2.imdecode(np.frombuffer(zz.read(name), np.uint8), cv2.IMREAD_GRAYSCALE)
            dst.parent.mkdir(parents=True, exist_ok=True)
            cv2.imencode(".png", cv2.resize(im, (256, 256), interpolation=cv2.INTER_AREA))[1].tofile(str(dst))

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(job, [todo[w::workers] for w in range(workers)]))
    (OUT / "KAYNAK.txt").write_text(__doc__ or "", encoding="utf-8")
    print(len(groups), "fındık içi,", len(list(OUT.glob("*/*/*.png"))), "kesit")


def evaluate() -> dict:
    import torch
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from torchvision.models import ResNet18_Weights, resnet18
    files = sorted(OUT.glob("*/*/*.png"))
    y = np.array([f.parts[-3] == "Damaged" for f in files]).astype(int)
    g = np.array([f"{f.parts[-3]}/{f.parts[-2]}" for f in files])
    net = resnet18(weights=ResNet18_Weights.DEFAULT)
    net.fc = torch.nn.Identity()
    net.eval()
    X = []
    with torch.no_grad():
        for i in range(0, len(files), 32):
            a = np.stack([cv2.imdecode(np.fromfile(str(f), np.uint8), 0) for f in files[i:i + 32]]).astype(np.float32) / 255
            t = (torch.from_numpy(a)[:, None].repeat(1, 3, 1, 1) - 0.45) / 0.225
            X.append(net(t).numpy())
    X = np.concatenate(X)
    prob, kernels = np.zeros(len(y)), sorted(set(g))
    for k in kernels:  # her seferinde bir fındık tamamen dışarıda
        te = g == k
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.01, class_weight="balanced", max_iter=2000)).fit(X[~te], y[~te])
        prob[te] = m.predict_proba(X[te])[:, 1]
    rows = [{"kernel": k, "damaged": int(y[g == k][0]), "p_mean": round(float(prob[g == k].mean()), 3),
             "slice_acc": round(float(((prob[g == k] > 0.5) == y[g == k]).mean()), 3)} for k in kernels]
    ok = [(r["p_mean"] > 0.5) == bool(r["damaged"]) for r in rows]
    res = {"source": "doi:10.17632/3wvvr7rz57.1 (CC BY 4.0)", "kernels": len(rows), "slices": len(files), "method": "ResNet18 öznitelikleri + lojistik regresyon, fındık bazında dışarıda bırakma",
           "kernel_accuracy": round(float(np.mean(ok)), 3), "kernel_correct": int(sum(ok)),
           "slice_accuracy": round(float(((prob > 0.5) == y).mean()), 3), "per_kernel": rows,
           "note": "Yalnızca 18 fındık içi: sonuç bir ön denemedir, genellenemez. Görüntüler laboratuvar röntgenidir."}
    (OUTPUTS / "kernel_xray.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["fetch", "evaluate"])
    a = ap.parse_args()
    fetch() if a.cmd == "fetch" else evaluate() if a.cmd == "evaluate" else ap.print_help()
