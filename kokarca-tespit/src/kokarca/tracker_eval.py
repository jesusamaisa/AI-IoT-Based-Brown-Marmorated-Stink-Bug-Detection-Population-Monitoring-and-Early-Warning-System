"""Sayım yönteminin parçalarını tek tek kapatarak (ablasyon) ve hazır takipçilerle karşılaştırarak ölçer.

Bütün satırlar aynı videoları ve aynı tespitleri kullanır; yalnızca sayma yöntemi değişir. Videolar yapaydır:
test fotoğraflarından birleştirilen dalın üzerinde gezinen kamera (data/test_videos).

  python -m kokarca.tracker_eval   -> outputs/tracker_eval.json
"""
from __future__ import annotations

import json
import sys
import types
from types import SimpleNamespace

import cv2
import numpy as np

from .config import DATA, OUTPUTS
from .tree_scan import DEFAULT_CONF, Counter, Motion, dedupe, tree_engine

TRUTH = {"A1": 8, "A2": 11, "A3": 0, "B1": 10, "B2": 8, "B3": 12}


def frames(name: str, fps: float = 5.0, side: int = 1280):
    cap = cv2.VideoCapture(str(DATA / "test_videos" / f"{name}.mp4"))
    assert cap.isOpened(), name
    src = cap.get(cv2.CAP_PROP_FPS)
    step, out, i = max(1, round(src / fps)), [], -1
    while cap.grab():
        i += 1
        if i % step == 0:
            ok, im = cap.retrieve()
            s = side / max(im.shape[:2])
            out.append((i / src, cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im))
    return out


class Still(Motion):
    """Kamera hareketi telafisi kapalı: her böceğin yerinde durduğu varsayılır."""

    def step(self, img):
        return np.float64([[1, 0, 0], [0, 1, 0]]), True


def ours(fr, dets, still=False, edge=True, min_hits=3, max_lost=600) -> int:
    c = Counter(min_hits=min_hits, max_lost=max_lost)
    if still:
        c.motion = Still()
    for (t, im), d in zip(fr, dets):
        c.update(im, dedupe([x for x in d if x.det_conf >= DEFAULT_CONF]), t)
    return len(c.result() if edge else [k for k in c.done + c.live if k.hits >= min_hits])


def standard(kind: str, fr, dets, buffer: int, min_hits: int = 3) -> int:
    """Ultralytics'in ByteTrack / BoT-SORT uygulaması. `lap` kurulu değilse eşleştirme SciPy ile çözülür (aynı problem)."""
    if "lap" not in sys.modules:
        try:
            import lap  # noqa: F401
        except ImportError:
            m = types.ModuleType("lap")
            m.__version__ = "scipy"
            sys.modules["lap"] = m
    from ultralytics.trackers.basetrack import BaseTrack
    from ultralytics.trackers.bot_sort import BOTSORT
    from ultralytics.trackers.byte_tracker import BYTETracker
    from ultralytics.trackers.utils import matching
    if sys.modules["lap"].__version__ == "scipy" and not hasattr(matching, "_ours"):
        matching._ours, f = True, matching.linear_assignment
        matching.linear_assignment = lambda c, thresh, use_lap=True: f(c, thresh, use_lap=False)
    BaseTrack.reset_id()
    a = SimpleNamespace(track_high_thresh=0.45, track_low_thresh=0.1, new_track_thresh=0.45, track_buffer=buffer, match_thresh=0.8,
                        fuse_score=True, gmc_method="sparseOptFlow", proximity_thresh=0.5, appearance_thresh=0.25, with_reid=False)
    tr = (BOTSORT if kind == "botsort" else BYTETracker)(a, frame_rate=30)
    seen: dict[int, int] = {}
    for (_, im), d in zip(fr, dets):
        d = dedupe(d)
        xy = np.array([[x.x1, x.y1, x.x2, x.y2] for x in d], np.float32).reshape(-1, 4)
        wh = np.concatenate([(xy[:, :2] + xy[:, 2:]) / 2, xy[:, 2:] - xy[:, :2]], 1)
        r = SimpleNamespace(conf=np.array([x.det_conf for x in d], np.float32), xyxy=xy, xywh=wh, cls=np.zeros(len(d), np.float32))
        for row in tr.update(r, im):
            seen[int(row[4])] = seen.get(int(row[4]), 0) + 1
    return sum(n >= min_hits for n in seen.values())


METHODS = {
    "Karelerdeki tespitlerin toplamı": lambda f, d: sum(len(dedupe([x for x in k if x.det_conf >= DEFAULT_CONF])) for k in d),
    "ByteTrack (varsayılan)": lambda f, d: standard("bytetrack", f, d, 30),
    "ByteTrack (uzun bellek)": lambda f, d: standard("bytetrack", f, d, 600),
    "BoT-SORT (varsayılan)": lambda f, d: standard("botsort", f, d, 30),
    "BoT-SORT (uzun bellek)": lambda f, d: standard("botsort", f, d, 600),
    "Yöntemimiz, hareket telafisi kapalı": lambda f, d: ours(f, d, still=True),
    "Yöntemimiz, uzun bellek kapalı": lambda f, d: ours(f, d, max_lost=30),
    "Yöntemimiz, en az 3 kare kuralı kapalı": lambda f, d: ours(f, d, min_hits=1),
    "Yöntemimiz, kenar kuralı kapalı": lambda f, d: ours(f, d, edge=False),
    "Yöntemimiz (tam)": ours,
}


def main() -> None:
    eng, rows = tree_engine(), {m: {} for m in METHODS}
    for v in TRUTH:
        fr = frames(v)
        dets = [eng.detect(im, conf=0.1, classify=False)[0] for _, im in fr]
        for m, f in METHODS.items():
            rows[m][v] = int(f(fr, dets))
        print(v, TRUTH[v], {m: rows[m][v] for m in rows}, flush=True)
    out = {"truth": TRUTH, "methods": {m: {"counts": r, "abs_error": sum(abs(r[v] - TRUTH[v]) for v in TRUTH),
                                           "mae": round(sum(abs(r[v] - TRUTH[v]) for v in TRUTH) / len(TRUTH), 2)} for m, r in rows.items()}}
    (OUTPUTS / "tracker_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    for m, r in out["methods"].items():
        print(f"{m:42s}", list(r["counts"].values()), r["mae"])


if __name__ == "__main__":
    main()
