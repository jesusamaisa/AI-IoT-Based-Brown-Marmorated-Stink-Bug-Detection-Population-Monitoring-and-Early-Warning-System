"""Ağaç taramada tekrar saymama testi: yapay bir "dal" üzerinde kamera gider ve geri döner.

Tespitler gerçek konumdan üretilir (titreme, kaçırma ve yanlış alarm eklenerek); yani model değil, sayaç sınanır.
Çalıştırma: python -m pytest tests -q   ya da   python tests/test_tree_scan.py
"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kokarca.infer import Detection  # noqa: E402
from kokarca.tree_scan import scan_video  # noqa: E402

W, H, FPS = 640, 480, 15


def scene(rng, n):
    big = np.full((900, 2400, 3), (60, 110, 70), np.uint8)
    for _ in range(1500):  # yaprak benzeri lekeler: hareket kestirimi için doku
        c, ax = (int(rng.integers(0, 2400)), int(rng.integers(0, 900))), (int(rng.integers(8, 45)), int(rng.integers(5, 20)))
        cv2.ellipse(big, c, ax, float(rng.integers(0, 180)), 0, 360, tuple(int(v) for v in rng.integers(30, 200, 3)), -1)
    pts = []
    while len(pts) < n:
        p = np.array([rng.uniform(150, 2250), rng.uniform(250, 650)])
        if all(np.hypot(*(p - q)) > 70 for q in pts):
            pts.append(p)
    return big, pts


def run(seed, n, miss=0.25, fp=0.05, there_and_back=True):
    rng = np.random.default_rng(seed)
    big, pts = scene(rng, n)
    T = 240
    cams = []
    for k in range(T):
        u = k / (T - 1)
        u = 1 - abs(2 * u - 1) if there_and_back else u
        cams.append((350 + u * 1700, 450 + 60 * np.sin(k / 25), 4 * np.sin(k / 30), 1 + 0.12 * np.sin(k / 40)))
    Ms = []
    path = Path(tempfile.mkdtemp()) / "v.mp4"
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for x, y, a, s in cams:
        M = cv2.getRotationMatrix2D((x, y), a, s)
        M[:, 2] += [W / 2 - x, H / 2 - y]
        Ms.append(M)
        vw.write(cv2.warpAffine(big, M, (W, H)))
    vw.release()
    seen = {i for i, p in enumerate(pts) if sum(30 < (q := M @ [*p, 1])[0] < W - 30 and 30 < q[1] < H - 30 for M in Ms[::3]) >= 4}
    it = iter(range(0, T, 3))

    def detect(_img):
        M, out = Ms[next(it)], []
        for p in pts:
            x, y = M @ [*p, 1]
            if 20 < x < W - 20 and 20 < y < H - 20 and rng.random() > miss:
                x, y, r = x + rng.normal(0, 3), y + rng.normal(0, 3), 20 * rng.uniform(0.9, 1.1)
                out.append(Detection(x - r, y - r, x + r, y + r, "halyomorpha_halys", float(rng.uniform(0.4, 0.9))))
        if rng.random() < fp:
            x, y = rng.uniform(40, W - 40), rng.uniform(40, H - 40)
            out.append(Detection(x - 20, y - 20, x + 20, y + 20, "halyomorpha_halys", 0.4))
        return out

    r = scan_video(path, vid_fps=5, detect=detect)
    return len(seen), r["summary"]["counts"]["halyomorpha_halys"], r["naive_sum"]


def test_there_and_back_counts_once():
    for seed, n in ((0, 12), (1, 25), (2, 6)):
        true, got, naive = run(seed, n)
        assert abs(got - true) <= max(1, 0.1 * true), (seed, true, got)
        assert naive > 5 * true


def test_empty_scene():
    assert run(3, 0, fp=0.1)[1] == 0


if __name__ == "__main__":
    for s, n in ((0, 12), (1, 25), (2, 6), (3, 0), (4, 40)):
        print("gerçek %d, sayılan %d, kare kare toplansaydı %d" % run(s, n))
