"""Çift kutu ayıklama ve kenardan yarım görünen böcek testleri. Çalıştırma: python -m pytest tests/test_dedupe.py -q"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kokarca.infer import Detection  # noqa: E402
from kokarca.tree_scan import Counter, dedupe  # noqa: E402

D = lambda x1, y1, x2, y2, c="halyomorpha_halys", s=0.8: Detection(x1, y1, x2, y2, c, s)


def test_same_insect_two_species_is_one():
    r = dedupe([D(10, 10, 60, 60, s=0.6), D(12, 11, 61, 62, "palomena_prasina", 0.9)])
    assert len(r) == 1 and r[0].det_class == "palomena_prasina"


def test_neighbours_and_cluster_stay():
    assert len(dedupe([D(10, 10, 60, 60), D(62, 10, 110, 60)])) == 2
    assert len(dedupe([D(0, 0, 200, 200, "yumurta_kumesi"), D(50, 50, 80, 80)])) == 2  # küme üstündeki böcek ayrı


def test_edge_only_track_not_counted():
    img = np.random.default_rng(0).integers(0, 255, (300, 400, 3), np.uint8)
    c = Counter()
    for t in range(5):
        c.update(img, [D(0, 100, 30, 150), D(200, 100, 250, 150)], t)
    assert len(c.result()) == 1
