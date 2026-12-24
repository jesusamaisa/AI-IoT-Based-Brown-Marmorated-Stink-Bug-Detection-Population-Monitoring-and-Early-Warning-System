"""Klasik görüntü işleme ile tuzak görüntülerinde aday böcek kutuları.

Bu modül iki amaçla kullanılır:
  1) Etiketlemeyi hızlandırmak için ön-etiket (Label Studio'ya "prediction" olarak gider).
  2) Raporda derin öğrenmeye karşı "baseline" (klasik yöntem) olarak.

Yöntem (tuzak yüzeyi beyaz/pembe ve parlaktır, böcekler daha koyudur):
  1. Tuzak maskesi: büyük bulanıklaştırılmış parlaklık + en büyük parlak bileşen.
  2. Arka plan tahmini: büyük çekirdekli medyan filtresi (yansımalar ve gölge düzelir).
  3. Fark = arka plan - görüntü  (koyu nesneler pozitif) + doygunluk (kahverengi böcekler).
  4. Eşikleme + morfoloji + bağlantılı bileşenler.
  5. Alan, en-boy, siyahlık ve renk ile filtre/sınıf:
       büyük + kahverengi  -> halyomorpha_halys
       büyük + yeşil       -> palomena_prasina
       küçük               -> diger_bocek
       çok siyah ve dikdörtgen/çok büyük (klips, bant, yem tutucu) -> atılır
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import cv2
import numpy as np


if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

@dataclass
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    cls: str
    score: float
    area: int = 0

    def as_dict(self):
        return asdict(self)


# Varsayılan parametreler 1600x1200 tuzak görüntüleri için ayarlandı; başka boyutta ölçeklenir.
REF_W = 1600


def trap_mask(img_bgr: np.ndarray) -> np.ndarray:
    h, w = img_bgr.shape[:2]
    small = cv2.resize(img_bgr, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    v = cv2.GaussianBlur(hsv[..., 2], (0, 0), 6)
    s = cv2.GaussianBlur(hsv[..., 1], (0, 0), 6)
    # Tuzak: parlak ve düşük-orta doygunluk (yeşil yapraklar doygun, gece arka planı karanlık)
    thr = max(90, int(np.percentile(v, 35)))
    m = ((v >= thr) & (s < 110)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n <= 1:
        return np.full((h, w), 255, np.uint8)
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    m = (lab == k).astype(np.uint8) * 255
    # içteki delikleri (böcekler, yem tutucu) doldur: dış kontur
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = np.zeros_like(m)
    cv2.drawContours(hull, [cv2.convexHull(max(cnts, key=cv2.contourArea))], -1, 255, -1)
    hull = cv2.erode(hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    return cv2.resize(hull, (w, h), interpolation=cv2.INTER_NEAREST)


def _bg(ch: np.ndarray, sc: float) -> np.ndarray:
    """Çeyrek çözünürlükte büyük medyan -> tuzak yüzeyinin yumuşak tahmini."""
    h, w = ch.shape[:2]
    q = cv2.resize(ch, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    k = max(31, int(61 * sc)) | 1
    q = cv2.medianBlur(q, k)
    return cv2.resize(q, (w, h), interpolation=cv2.INTER_LINEAR)


def _split(comp: np.ndarray, sm: np.ndarray, ox: int, oy: int, high_thr: int, min_part: float):
    """Bitişik böcekleri ayırmak için bileşen içinde artan eşikle yeniden bölütleme."""
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    for t in (high_thr, high_thr + 8, high_thr + 16, high_thr + 26):
        sub = ((sm >= t) & comp).astype(np.uint8)
        sub = cv2.morphologyEx(sub, cv2.MORPH_OPEN, k3)
        n, lab, st, _ = cv2.connectedComponentsWithStats(sub)
        parts = [j for j in range(1, n) if st[j, cv2.CC_STAT_AREA] >= min_part]
        if len(parts) >= 2:
            out = []
            for j in parts:
                x, y, bw, bh, _ = st[j]
                part = cv2.dilate((lab[y:y + bh, x:x + bw] == j).astype(np.uint8), k3) > 0
                out.append((ox + x, oy + y, bw, bh, part))
            return out
    h, w = comp.shape
    return [(ox, oy, w, h, comp)]


def detect(img_bgr: np.ndarray, *, low_thr: int = 13, high_thr: int = 24, min_area_small: int = 60,
           min_area_bug: int = 1100, max_area: int = 60000, return_debug: bool = False,
           object_scale: float = 1.0):
    """object_scale: böceklerin tuzak görüntüsüne göre kaç kat büyük göründüğü (yakın çekim ~5)."""
    if object_scale != 1.0:
        hh, ww = img_bgr.shape[:2]
        small = cv2.resize(img_bgr, (max(64, int(ww / object_scale)), max(48, int(hh / object_scale))),
                           interpolation=cv2.INTER_AREA)
        fx, fy = ww / small.shape[1], hh / small.shape[0]
        res = _detect(small, low_thr=low_thr, high_thr=high_thr, min_area_small=min_area_small,
                     min_area_bug=min_area_bug, max_area=max_area, return_debug=False, _fixed_sc=1.0)
        for b in res:
            b.x1, b.x2, b.y1, b.y2 = b.x1 * fx, b.x2 * fx, b.y1 * fy, b.y2 * fy
        return res
    return _detect(img_bgr, low_thr=low_thr, high_thr=high_thr, min_area_small=min_area_small,
                   min_area_bug=min_area_bug, max_area=max_area, return_debug=return_debug)


def _detect(img_bgr, *, low_thr, high_thr, min_area_small, min_area_bug, max_area, return_debug, _fixed_sc=None):
    h, w = img_bgr.shape[:2]
    sc = _fixed_sc or (w / REF_W)
    a_sc = sc * sc
    mask = trap_mask(img_bgr)

    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    L = lab[..., 0]
    diff = cv2.subtract(_bg(L, sc), L)
    da = lab[..., 1].astype(np.int16) - _bg(lab[..., 1], sc).astype(np.int16)
    db = lab[..., 2].astype(np.int16) - _bg(lab[..., 2], sc).astype(np.int16)
    chroma = np.clip(np.sqrt(da.astype(np.float32) ** 2 + db.astype(np.float32) ** 2) * 1.6, 0, 255).astype(np.uint8)
    score_map = cv2.GaussianBlur(cv2.max(diff, chroma), (0, 0), 1.5 * max(sc, 0.5))

    # Histerezis: düşük eşikte bölge, içinde yüksek eşiği geçen piksel olmalı
    low = ((score_map >= low_thr) & (mask > 0)).astype(np.uint8) * 255
    low = cv2.morphologyEx(low, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    low = cv2.morphologyEx(low, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    high = score_map >= high_thr

    n, labels, stats, _ = cv2.connectedComponentsWithStats(low)
    comps = []  # (x, y, bw, bh, comp_mask)
    split_area = 3200 * a_sc
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        if area < min_area_small * a_sc or area > max_area * a_sc:
            continue
        comp = labels[y:y + bh, x:x + bw] == i
        if area > split_area:
            comps.extend(_split(comp, score_map[y:y + bh, x:x + bw], x, y, high_thr,
                                0.45 * min_area_bug * a_sc))
        else:
            comps.append((x, y, bw, bh, comp))

    boxes: list[Box] = []
    for x, y, bw, bh, comp in comps:
        area = int(comp.sum())
        if area > 14000 * a_sc:                # bant, yaprak, büyük gölge
            continue
        sm = score_map[y:y + bh, x:x + bw][comp]
        if not high[y:y + bh, x:x + bw][comp].any():
            continue
        ar = max(bw, bh) / max(1, min(bw, bh))
        fill = area / float(bw * bh)
        if ar > 4.0 or fill < 0.28:          # çizgi, ip, kırışıklık
            continue
        meanL = float(L[y:y + bh, x:x + bw][comp].mean())
        meanS = float(hsv[..., 1][y:y + bh, x:x + bw][comp].mean())
        hue = float(np.median(hsv[..., 0][y:y + bh, x:x + bw][comp]))
        contrast = float(sm.mean())
        cnts, _ = cv2.findContours(comp.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        per = max(1.0, cv2.arcLength(max(cnts, key=cv2.contourArea), True))
        circ = 4 * np.pi * area / (per * per)
        # Yem tutucu disk (simsiyah + dairesel), klips/bant (simsiyah + dikdörtgen dolu)
        if meanL < 55 and area > 2500 * a_sc and (circ > 0.80 or fill > 0.85):
            continue
        big = area >= min_area_bug * a_sc and contrast >= 18
        if big:
            cls = "palomena_prasina" if (30 <= hue <= 85 and meanS > 70) else "halyomorpha_halys"
        else:
            cls = "diger_bocek"
        conf = float(np.clip(0.25 + contrast / 100.0, 0.25, 0.95))
        pad = max(2, int(0.06 * max(bw, bh)))
        boxes.append(Box(float(max(0, x - pad)), float(max(0, y - pad)), float(min(w, x + bw + pad)), float(min(h, y + bh + pad)),
                         cls, round(conf, 3), int(area)))
    if return_debug:
        return boxes, {"mask": mask, "score": score_map, "bin": low}
    return boxes


COLORS = {"halyomorpha_halys": (0, 140, 255), "palomena_prasina": (60, 200, 60),
          "nezara_viridula": (200, 200, 0), "diger_bocek": (200, 60, 200)}


def draw(img_bgr: np.ndarray, boxes, thickness: int = 3) -> np.ndarray:
    out = img_bgr.copy()
    for b in boxes:
        d = b if isinstance(b, dict) else b.as_dict()
        c = COLORS.get(d["cls"], (0, 0, 255))
        cv2.rectangle(out, (int(d["x1"]), int(d["y1"])), (int(d["x2"]), int(d["y2"])), c, thickness)
    return out


# --------------------------------------------------------------------------- toplu çalıştırma
def run_all() -> dict:
    """Tüm envantere ön-etiket üretir -> data/interim/prelabels.json"""
    import json
    from concurrent.futures import ThreadPoolExecutor

    from .config import INTERIM
    from .dataset import IMAGES, load_inventory

    inv = load_inventory()

    def work(row):
        im = cv2.imread(str(IMAGES / f"{row.image_id}.jpg"))
        if row.kind == "trap":
            bx = detect(im)
        elif row.kind == "closeup":
            # Enes'in örnekleri: hepsi kahverengi kokarca; küçük/soluk parçalar (kâğıt kıvrımı) atılır
            bx = [b for b in detect(im, object_scale=4.0) if b.cls != "diger_bocek" or b.score > 0.55]
            for b in bx:
                b.cls = "halyomorpha_halys"
        else:
            bx = []  # internet görselleri: model-destekli ön-etiket (labelstudio.py) veya elle
        return row.image_id, {"width": int(im.shape[1]), "height": int(im.shape[0]),
                              "boxes": [b.as_dict() for b in bx], "source": "classical_cv"}

    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(work, inv.itertuples()))
    (INTERIM / "prelabels.json").write_text(json.dumps(res), encoding="utf-8")
    n = sum(len(v["boxes"]) for v in res.values())
    print(f"[ön-etiket] {len(res)} görsel, {n} kutu -> data/interim/prelabels.json")
    return res


if __name__ == "__main__":
    run_all()
