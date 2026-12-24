"""Çıkarım çekirdeği: tespit + (isteğe bağlı) SAHI + tür sınıflandırıcı füzyonu.

Web arka ucu, zaman serisi ve analiz modülleri bu sınıfı kullanır.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .config import MODELS, cfg, class_tr, classes

DEFAULT_DET = ["best", "tuzak2_yolo11s", "yolo11s_all", "yolo11n_all", "yolov8s_all"]
DEFAULT_CLS = ["cls_yolo11s", "cls_yolo11n"]
KOKARCA = {"halyomorpha_halys", "palomena_prasina", "nezara_viridula"}


def _find(cands: list[str]) -> Path | None:
    for c in cands:
        p = MODELS / f"{c}.pt"
        if p.exists():
            return p
    return None


@dataclass
class Detection:
    x1: float
    y1: float
    x2: float
    y2: float
    det_class: str
    det_conf: float
    species: str | None = None
    species_conf: float | None = None
    species_top3: list = field(default_factory=list)

    @property
    def final_class(self) -> str:
        # Füzyon kuralı: tespit modeli kutuyu kokarca saydıysa ve sınıflandırıcı yeterince eminse türü sınıflandırıcı belirler.
        # 'Diğer böcek' kutuları kokarcaya çevrilmez: internet fotoğraflarıyla eğitilen sınıflandırıcı tuzaktaki toz/lekeleri
        # tanımaz ve testte bu kutuların %40'ını kokarca sanıp sayımı ikiye katlamıştı.
        if self.species and self.species_conf is not None and self.species_conf >= 0.60:
            if self.det_class in KOKARCA:
                return self.species
        return self.det_class

    def as_dict(self) -> dict:
        return {"x1": self.x1, "y1": self.y1, "x2": self.x2, "y2": self.y2,
                "det_class": self.det_class, "det_conf": round(self.det_conf, 3),
                "species": self.species, "species_conf": None if self.species_conf is None else round(self.species_conf, 3),
                "species_top3": self.species_top3, "cls": self.final_class, "label_tr": class_tr(self.final_class)}


class Engine:
    _lock = threading.Lock()

    def __init__(self, det_path: Path | None = None, cls_path: Path | None = None):
        from ultralytics import YOLO
        self.det_path = det_path or _find(DEFAULT_DET)
        self.cls_path = cls_path or _find(DEFAULT_CLS)
        if self.det_path is None:
            raise FileNotFoundError("models/ altında tespit modeli yok. Önce: python -m kokarca.train compare")
        meta = self.det_path.with_suffix(".json")
        self.meta = json.loads(meta.read_text()) if meta.exists() else {}
        self.imgsz = int(self.meta.get("imgsz", cfg()["training"]["imgsz"]))
        self.conf = float(self.meta.get("conf", 0.25))  # doğrulama karelerinde seçilen eşik (kokarca.trap_compare)
        if self.meta.get("kind") == "RTDETR":
            from ultralytics import RTDETR
            self.det = RTDETR(str(self.det_path))
        else:
            self.det = YOLO(str(self.det_path))
        self.cls = YOLO(str(self.cls_path)) if self.cls_path else None
        self.names = classes()
        self.device = cfg()["training"]["device"]
        try:
            import torch
            if not torch.cuda.is_available():
                self.device = "cpu"
        except Exception:  # noqa: BLE001
            self.device = "cpu"

    # ------------------------------------------------------------------ tespit
    def detect(self, img_bgr: np.ndarray, conf: float | None = None, iou: float = 0.5, sahi: bool = False,
               classify: bool = True, min_crop: int = 28) -> tuple[list[Detection], dict]:
        conf = self.conf if conf is None else conf
        t0 = time.perf_counter()
        with self._lock:
            dets = self._sahi(img_bgr, conf) if sahi else self._plain(img_bgr, conf, iou)
            t_det = time.perf_counter() - t0
            if classify and self.cls is not None:
                self._classify(img_bgr, dets, min_crop)
        info = {"det_ms": round(t_det * 1000, 1), "total_ms": round((time.perf_counter() - t0) * 1000, 1),
                "model": self.det_path.stem, "classifier": self.cls_path.stem if self.cls_path else None,
                "sahi": sahi, "imgsz": self.imgsz}
        return dets, info

    def _plain(self, img, conf, iou):
        r = self.det.predict(img, conf=conf, iou=iou, imgsz=self.imgsz, verbose=False, device=self.device,
                             max_det=1000)[0]
        b = r.boxes
        out = []
        for xyxy, c, s in zip(b.xyxy.cpu().numpy(), b.cls.cpu().numpy().astype(int), b.conf.cpu().numpy()):
            out.append(Detection(*map(float, xyxy), det_class=self.names[c], det_conf=float(s)))
        return out

    def _sahi(self, img, conf, slice_px: int = 640, overlap: float = 0.2):
        """SAHI: görüntüyü örtüşen dilimlere böl, her dilimde tespit et, NMS ile birleştir."""
        from sahi import AutoDetectionModel
        from sahi.predict import get_sliced_prediction
        m = _sahi_model(str(self.det_path), conf, self.device, slice_px)
        res = get_sliced_prediction(img[:, :, ::-1].copy(), m, slice_height=slice_px, slice_width=slice_px,
                                    overlap_height_ratio=overlap, overlap_width_ratio=overlap,
                                    perform_standard_pred=True, postprocess_type="NMS",
                                    postprocess_match_threshold=0.5, verbose=0)
        out = []
        for o in res.object_prediction_list:
            bb = o.bbox
            out.append(Detection(float(bb.minx), float(bb.miny), float(bb.maxx), float(bb.maxy),
                                 det_class=o.category.name, det_conf=float(o.score.value)))
        return out

    def _classify(self, img, dets, min_crop):
        crops, idx = [], []
        h, w = img.shape[:2]
        for i, d in enumerate(dets):
            bw, bh = d.x2 - d.x1, d.y2 - d.y1
            if max(bw, bh) < min_crop:
                continue
            pad = 0.15 * max(bw, bh)
            x1, y1 = int(max(0, d.x1 - pad)), int(max(0, d.y1 - pad))
            x2, y2 = int(min(w, d.x2 + pad)), int(min(h, d.y2 + pad))
            crops.append(img[y1:y2, x1:x2])
            idx.append(i)
        for k in range(0, len(crops), 64):
            rs = self.cls.predict(crops[k:k + 64], imgsz=320, verbose=False, device=self.device)
            for j, r in zip(idx[k:k + 64], rs):
                p = r.probs
                top = np.argsort(-p.data.cpu().numpy())[:3]
                dets[j].species = self.cls.names[int(p.top1)]
                dets[j].species_conf = float(p.top1conf)
                dets[j].species_top3 = [[self.cls.names[int(t)], round(float(p.data[int(t)]), 3)] for t in top]


@lru_cache(maxsize=4)
def _sahi_model(path, conf, device, slice_px):
    from sahi import AutoDetectionModel
    return AutoDetectionModel.from_pretrained(model_type="ultralytics", model_path=path, confidence_threshold=conf,
                                              device="cuda:0" if device == 0 else str(device), image_size=slice_px)


@lru_cache(maxsize=1)
def engine() -> Engine:
    return Engine()


def summarize(dets: list[Detection]) -> dict:
    counts = {c: 0 for c in classes()}
    for d in dets:
        counts[d.final_class] = counts.get(d.final_class, 0) + 1
    n_halys = counts.get("halyomorpha_halys", 0)
    a = cfg()["alert"]
    if n_halys >= a["weekly_new_action"]:
        level, msg = "yüksek", ("Tuzakta yoğun kahverengi kokarca var. Bölgenizdeki il/ilçe tarım müdürlüğüne "
                                "bildirin; ilaçlama kararını uzman önerisi ve hasat öncesi bekleme süresine göre verin.")
    elif n_halys >= a["weekly_new_warn"]:
        level, msg = "orta", ("Kahverengi kokarca sayısı artıyor. Tuzağı 2-3 günde bir kontrol edin, bahçe kenarı ve "
                              "çit bitkilerini gözden geçirin.")
    elif n_halys > 0:
        level, msg = "düşük", "Az sayıda kahverengi kokarca var. Haftalık izlemeye devam edin."
    else:
        level, msg = "yok", "Kahverengi kokarca tespit edilmedi."
    return {"counts": counts, "counts_tr": {class_tr(k): v for k, v in counts.items()},
            "kokarca_total": sum(counts[c] for c in KOKARCA if c in counts), "alert_level": level, "advice": msg}


COLORS = {"halyomorpha_halys": (0, 140, 255), "palomena_prasina": (60, 200, 60),
          "nezara_viridula": (200, 200, 0), "diger_bocek": (200, 60, 200)}


def draw(img_bgr: np.ndarray, dets: list[Detection], show_label: bool = True) -> np.ndarray:
    out = img_bgr.copy()
    th = max(2, img_bgr.shape[1] // 600)
    for d in dets:
        c = COLORS.get(d.final_class, (0, 0, 255))
        cv2.rectangle(out, (int(d.x1), int(d.y1)), (int(d.x2), int(d.y2)), c, th)
        if show_label and d.final_class != "diger_bocek":
            cv2.putText(out, f"{d.det_conf:.2f}", (int(d.x1), int(d.y1) - 4), cv2.FONT_HERSHEY_SIMPLEX,
                        0.4 * th, c, max(1, th // 2), cv2.LINE_AA)
    return out


def imread(path: str | Path) -> np.ndarray:
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
