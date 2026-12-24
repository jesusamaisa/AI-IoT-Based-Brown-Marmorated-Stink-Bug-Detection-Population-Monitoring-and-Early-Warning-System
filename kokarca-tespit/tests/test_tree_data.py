"""Ağaç modeli veri setinin denetimi: sızıntı, etiket biçimi, boş parçalar. Çalıştırma: python -m pytest tests/test_tree_data.py -q"""
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "data" / "tree"
pytestmark = pytest.mark.skipif(not (T / "manifest.csv").exists(), reason="veri seti kurulmamış")


@pytest.fixture(scope="module")
def man():
    return pd.read_csv(T / "manifest.csv")


def test_files_unique_and_present(man):
    assert man.file.is_unique
    have = {p.name for p in (T / "images").iterdir()}
    assert not set(man.file) - have


def test_labels_valid(man):
    bad = []
    for r in man.itertuples():
        rows = [l.split() for l in (T / "labels" / f"{Path(r.file).stem}.txt").read_text().splitlines()]
        if len(rows) != r.boxes:
            bad.append(r.file)
        for q in rows:
            k, x, y, w, h = int(q[0]), *map(float, q[1:])
            if not (0 <= k < 5 and 0 < w <= 1 and 0 < h <= 1 and min(x - w / 2, y - h / 2) > -5e-3 and max(x + w / 2, y + h / 2) < 1.005):
                bad.append(r.file)
    assert not bad, bad[:5]


def test_background_same_split_as_source(man):
    """Bir fotoğrafın boş parçası kendisiyle aynı bölümde olmalı."""
    sp = man.set_index("file").split
    bg = man[man["class"] == "bos"]
    assert len(bg) > 0 and all(sp[f] == sp[f.removeprefix("bos_")] for f in bg.file)


def test_stage_photographers_not_shared(man):
    a = pd.read_csv(ROOT / "data" / "external" / "inat_stage" / "attribution.csv").drop_duplicates("file").set_index("file").attribution
    ref = set(pd.read_csv(ROOT / "data" / "cls" / "manifest.csv").iloc[:, 0].astype(str).map(lambda p: Path(p).name))
    m = man[man.file.isin(a.index) & ~man.file.isin(ref)]
    n = m.assign(author=m.file.map(a)).groupby("author").split.nunique()
    assert len(m) > 0 and (n == 1).all(), n[n > 1]
