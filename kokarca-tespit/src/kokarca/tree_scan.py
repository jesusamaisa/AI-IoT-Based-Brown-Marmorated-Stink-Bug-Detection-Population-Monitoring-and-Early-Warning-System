"""Ağaç tarama: dal/yaprak videosunda böcekleri bul, aynı böceği iki kez saymadan ağaç başına sayı ver.

Yöntem
  1. Videodan saniyede birkaç kare alınır (vid_fps).
  2. Her karede ağaç modeli (models/agac_*.pt) böcekleri bulur.
  3. Kareler arası kamera hareketi ORB + RANSAC benzerlik dönüşümüyle kestirilir. Bilinen her böceğin yeri bu
     hareketle yeni kareye taşınır; kamera dönüp aynı dala gelince böcek eski kimliğini korur.
  4. Tespitler taşınmış konumlarla Macar algoritmasıyla eşleştirilir. En az `min_hits` karede görülen iz sayılır.
  5. Tür, izin bütün karelerindeki güven ağırlıklı oylamayla belirlenir.

  python -m kokarca.tree_scan video.mp4
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import MODELS, class_tr, classes
from .infer import COLORS as BASE_COLORS, KOKARCA, Detection, Engine

TREE_DET = ["agac_yolo11s", "agac_yolo11n"]
# Tür sınıflandırıcı (cls_yolo11s) ağaç taramada varsayılan olarak kapalı: doğrulama bölümünde tür doğruluğunu 0,875'ten 0,846'ya düşürdü.
DEFAULT_CONF = 0.45  # doğrulama bölümünde seçildi (outputs/tree_results.json → val_by_conf)
CLUSTER = "yumurta_kumesi"
COLORS = {**BASE_COLORS, CLUSTER: (60, 60, 230)}


def tree_model_path() -> Path | None:
    return next((MODELS / f"{n}.pt" for n in TREE_DET if (MODELS / f"{n}.pt").exists()), None)


@lru_cache(maxsize=1)
def tree_engine() -> Engine:
    p = tree_model_path()
    if p is None:
        raise FileNotFoundError("Ağaç modeli yok. Önce: python -m kokarca.tree_train")
    e = Engine(det_path=p)
    e.names = [e.det.names[i] for i in range(len(e.det.names))]  # ağaç modelinde ek olarak yumurta_kumesi var
    return e


# --------------------------------------------------------------------------- kamera hareketi
class Motion:
    """Ardışık kareler arası 2x3 benzerlik dönüşümü (önceki kare -> yeni kare)."""

    def __init__(self, width: int = 640):
        self.w, self.orb = width, cv2.ORB_create(1200, fastThreshold=10)
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.prev = None

    def step(self, img: np.ndarray) -> tuple[np.ndarray, bool]:
        s = self.w / img.shape[1]
        g = cv2.cvtColor(cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        kp, des = self.orb.detectAndCompute(g, None)
        cur = (np.float32([k.pt for k in kp]) / s if kp else np.zeros((0, 2), np.float32), des)
        old, self.prev = self.prev, cur
        eye = np.float64([[1, 0, 0], [0, 1, 0]])
        if old is None:
            return eye, True
        if old[1] is None or des is None or len(old[0]) < 12 or len(cur[0]) < 12:
            return eye, False
        good = [m[0] for m in self.bf.knnMatch(old[1], des, k=2) if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
        if len(good) < 12:
            return eye, False
        M, inl = cv2.estimateAffinePartial2D(old[0][[m.queryIdx for m in good]], cur[0][[m.trainIdx for m in good]],
                                             method=cv2.RANSAC, ransacReprojThreshold=6.0)
        if M is None or inl.sum() < 10 or not 0.5 < np.hypot(M[0, 0], M[1, 0]) < 2.0:
            return eye, False
        return M, True


def dedupe(dets: list[Detection]) -> list[Detection]:
    """Aynı böceğe iki tür için çizilen kutulardan güveni yükseği kalır (YOLO'nun elemesi yalnızca aynı tür içinde yapılır)."""
    keep: list[Detection] = []
    for d in sorted(dets, key=lambda d: -d.det_conf):
        for k in keep:
            w, h = min(d.x2, k.x2) - max(d.x1, k.x1), min(d.y2, k.y2) - max(d.y1, k.y1)
            inter = max(0.0, w) * max(0.0, h)
            a, b = (d.x2 - d.x1) * (d.y2 - d.y1), (k.x2 - k.x1) * (k.y2 - k.y1)
            inside = inter / max(1.0, min(a, b)) > 0.85 and CLUSTER not in (d.det_class, k.det_class)
            if inter / max(1.0, a + b - inter) > 0.5 or inside:
                break
        else:
            keep.append(d)
    return keep


# --------------------------------------------------------------------------- izler
@dataclass
class Track:
    id: int
    cx: float
    cy: float
    w: float
    h: float
    first: float
    last: float
    hits: int = 0
    inner: int = 0  # karenin kenarına değmeden, bütün göründüğü kare sayısı
    lost: int = 0
    drift: float = 0.0
    votes: dict = field(default_factory=dict)
    best_conf: float = 0.0
    crop: np.ndarray | None = None
    size: float = 0.0  # en güvenli karede kutunun kenarı / görüntünün uzun kenarı ("biraz daha yaklaş" uyarısı)

    @property
    def cls(self) -> str:
        return max(self.votes, key=self.votes.get)

    def move(self, M: np.ndarray, ok: bool) -> None:
        self.cx, self.cy = M @ np.array([self.cx, self.cy, 1.0])
        s = float(np.hypot(M[0, 0], M[1, 0]))
        self.w, self.h = self.w * s, self.h * s
        if not ok:
            self.drift += 0.6  # hareket kestirilemedi: konuma daha az güven

    def hit(self, d: Detection, t: float, img: np.ndarray) -> None:
        a = 1.0 if self.hits == 0 else 0.7
        self.cx += a * ((d.x1 + d.x2) / 2 - self.cx)
        self.cy += a * ((d.y1 + d.y2) / 2 - self.cy)
        self.w += a * (d.x2 - d.x1 - self.w)
        self.h += a * (d.y2 - d.y1 - self.h)
        self.hits, self.lost, self.last, self.drift = self.hits + 1, 0, t, 0.0
        mx, my = 0.006 * img.shape[1], 0.006 * img.shape[0]
        self.inner += d.x1 > mx and d.y1 > my and d.x2 < img.shape[1] - mx and d.y2 < img.shape[0] - my
        self.votes[d.final_class] = self.votes.get(d.final_class, 0.0) + d.det_conf
        if d.det_conf > self.best_conf:
            self.best_conf = d.det_conf
            H, W = img.shape[:2]
            self.size = float(np.sqrt(max(0.0, (d.x2 - d.x1) * (d.y2 - d.y1))) / max(H, W))
            p = 0.35 * max(d.x2 - d.x1, d.y2 - d.y1)
            c = img[int(max(0, d.y1 - p)):int(min(H, d.y2 + p)), int(max(0, d.x1 - p)):int(min(W, d.x2 + p))]
            if c.size:
                k = 220 / max(c.shape[:2])
                self.crop = cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)


class Counter:
    """Karelerden benzersiz böcek sayısı üretir."""

    def __init__(self, min_hits: int = 3, max_lost: int = 600, gate: float = 1.1):
        self.min_hits, self.max_lost, self.gate = min_hits, max_lost, gate
        self.live: list[Track] = []
        self.done: list[Track] = []
        self.motion = Motion()
        self._id = 0

    def update(self, img: np.ndarray, dets: list[Detection], t: float) -> list[tuple[Track, Detection]]:
        from scipy.optimize import linear_sum_assignment
        M, ok = self.motion.step(img)
        for k in self.live:
            k.move(M, ok)
        pairs: list[tuple[Track, Detection]] = []
        free = set(range(len(dets)))
        if self.live and dets:
            C = np.full((len(self.live), len(dets)), 1e3)
            for i, k in enumerate(self.live):
                for j, d in enumerate(dets):
                    dw, dh = d.x2 - d.x1, d.y2 - d.y1
                    size = max((k.w + k.h) / 2, (dw + dh) / 2, 1.0)
                    dist = np.hypot((d.x1 + d.x2) / 2 - k.cx, (d.y1 + d.y2) / 2 - k.cy) / size
                    ratio = np.sqrt((dw * dh) / max(1.0, k.w * k.h))
                    if dist < self.gate + min(1.5, k.drift + 0.02 * k.lost) and 0.4 < ratio < 2.5:
                        C[i, j] = dist + 0.2 * abs(np.log(ratio)) + 0.005 * k.lost
            for i, j in zip(*linear_sum_assignment(C)):
                if C[i, j] < 1e3:
                    self.live[i].hit(dets[j], t, img)
                    pairs.append((self.live[i], dets[j]))
                    free.discard(j)
        hit = {id(k) for k, _ in pairs}
        for k in self.live:
            if id(k) not in hit:
                k.lost += 1
        for j in free:
            self._id += 1
            d = dets[j]
            k = Track(self._id, (d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, d.x2 - d.x1, d.y2 - d.y1, t, t)
            k.hit(d, t, img)
            self.live.append(k)
            pairs.append((k, d))
        # tek karelik gürültü çabuk, doğrulanmış böcek geç unutulur
        keep = []
        for k in self.live:
            limit = self.max_lost if k.hits >= self.min_hits else 6
            (keep if k.lost <= limit else self.done).append(k)
        self.live = keep
        return pairs

    def result(self) -> list[Track]:
        # yalnızca kenardan yarım görünen iz sayılmaz: böcek kareye tam girince zaten ayrı iz olarak sayılır
        return [k for k in self.done + self.live if k.hits >= self.min_hits and k.inner >= 1]


# --------------------------------------------------------------------------- tarama
def _summary(cls_list: list[str]) -> dict:
    counts = {c: cls_list.count(c) for c in [*classes(), CLUSTER]}
    return {"counts": counts, "counts_tr": {class_tr(k): v for k, v in counts.items()},
            "clusters": counts[CLUSTER],
            "kokarca_total": sum(v for k, v in counts.items() if k in KOKARCA)}


def _annotate(img, pairs, min_hits) -> np.ndarray:
    out = img.copy()
    th = max(2, img.shape[1] // 400)
    for k, d in pairs:
        c = COLORS.get(k.cls, (0, 0, 255)) if k.hits >= min_hits else (170, 170, 170)
        cv2.rectangle(out, (int(d.x1), int(d.y1)), (int(d.x2), int(d.y2)), c, th)
        cv2.putText(out, f"#{k.id}", (int(d.x1), int(max(14, d.y1 - 5))), cv2.FONT_HERSHEY_SIMPLEX, 0.35 * th, c, th // 2 + 1, cv2.LINE_AA)
    return out


def scan_video(path: str | Path, conf: float = DEFAULT_CONF, vid_fps: float = 5.0, max_seconds: float = 120.0,
               classify: bool = False, max_side: int = 1280, detect=None, progress=None) -> dict:
    """Videoyu tarar. `detect(img) -> list[Detection]` verilirse model yerine o kullanılır (test için)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError("video açılamadı")
    src_fps = cap.get(cv2.CAP_PROP_FPS)
    src_fps = src_fps if 1 <= src_fps <= 240 else 30.0
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    step = max(1, round(src_fps / vid_fps))
    if detect is None:
        eng = tree_engine()

        def detect(img):
            return eng.detect(img, conf=conf, classify=classify)[0]
    counter, best, n_seen, i = Counter(), (None, -1), 0, -1
    timeline = []
    while True:
        i += 1
        if not cap.grab() or i / src_fps > max_seconds:
            break
        if i % step:
            continue
        ok, img = cap.retrieve()
        if not ok:
            break
        s = max_side / max(img.shape[:2])
        if s < 1:
            img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        dets = dedupe(detect(img))
        pairs = counter.update(img, dets, i / src_fps)
        n_seen += 1
        n_kok = sum(1 for k, _ in pairs if k.hits >= counter.min_hits and k.cls in KOKARCA)
        timeline.append({"t": round(i / src_fps, 2), "visible": n_kok})
        if n_kok > best[1]:
            best = (_annotate(img, pairs, counter.min_hits), n_kok)
        if progress:
            progress(min(1.0, i / total) if total > 0 else 0.0)
    cap.release()
    if n_seen == 0:
        raise ValueError("videodan kare okunamadı")
    tracks = sorted(counter.result(), key=lambda k: (k.cls not in KOKARCA, -k.best_conf))
    return {"kind": "video", "summary": _summary([k.cls for k in tracks]), "tracks": tracks, "best_frame": best[0],
            "frames": n_seen, "seconds": round(i / src_fps, 1), "timeline": timeline,
            "naive_sum": sum(p["visible"] for p in timeline)}


def scan_photos(images: list[np.ndarray], conf: float = DEFAULT_CONF, classify: bool = False) -> dict:
    """Fotoğraflar arasında kamera hareketi izlenemez: her fotoğraf ağacın ayrı bir yeri sayılır ve toplanır."""
    eng, tracks, best, tl = tree_engine(), [], (None, -1), []
    for i, img in enumerate(images):
        dets = dedupe(eng.detect(img, conf=conf, classify=classify)[0])
        pairs = []
        for d in dets:
            k = Track(len(tracks) + 1, 0, 0, 1, 1, i, i)
            k.hit(d, i, img)
            tracks.append(k)
            pairs.append((k, d))
        n = sum(1 for k, _ in pairs if k.cls in KOKARCA)
        tl.append({"t": i, "visible": n})
        if n > best[1]:
            best = (_annotate(img, pairs, 1), n)
    tracks.sort(key=lambda k: (k.cls not in KOKARCA, -k.best_conf))
    return {"kind": "photos", "summary": _summary([k.cls for k in tracks]), "tracks": tracks, "best_frame": best[0],
            "frames": len(images), "seconds": 0, "timeline": tl, "naive_sum": len(tracks)}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanım: python -m kokarca.tree_scan video.mp4")
    else:
        r = scan_video(sys.argv[1])
        print(json.dumps({"sayım": r["summary"]["counts_tr"], "kare": r["frames"], "saniye": r["seconds"],
                          "kare_toplamı (tekrarlı)": r["naive_sum"]}, ensure_ascii=False, indent=1))
