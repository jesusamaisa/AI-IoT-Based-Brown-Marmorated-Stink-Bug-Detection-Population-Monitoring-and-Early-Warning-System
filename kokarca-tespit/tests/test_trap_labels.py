"""Düzeltilmiş tuzak etiketleri: hangi kutu eğitime girer, belirsiz bölge nasıl gizlenir, test kareleri dışarıda mı?"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kokarca.trap_compare import best_threshold  # noqa: E402
from kokarca.trap_labels import SOURCE, frame_labels, mask_unsure  # noqa: E402

BOS = {"kokarca": [], "yesil": [], "diger": [], "bocek_degil": [], "emin_degil": []}


def test_auto_boxes_only_fill_gaps_as_small_insects():
    k = BOS | {"kokarca": [[100, 100, 200, 200]], "bocek_degil": [[500, 500, 600, 600]]}
    auto = [[0, 105, 105, 205, 205],   # zaten kokarca
            [0, 505, 505, 595, 595],   # böcek değil diye işaretli
            [0, 800, 800, 900, 900],   # büyük, onaylanmamış kokarca: atılır
            [3, 300, 300, 320, 320]]   # küçük böcek: kalır
    assert frame_labels(k, auto) == [(0, [100, 100, 200, 200]), (3, [300, 300, 320, 320])]


def test_unsure_area_is_grey_but_known_bug_stays_visible():
    img = np.zeros((300, 300, 3), np.uint8)
    out = mask_unsure(img, BOS | {"emin_degil": [[50, 50, 150, 150]], "kokarca": [[100, 100, 200, 200]]})
    assert (out[60, 60] == 114).all() and (out[120, 120] == 0).all() and (out[250, 250] == 0).all()
    assert (img == 0).all()  # asıl görüntü değişmez


@pytest.mark.skipif(not SOURCE.exists(), reason="düzeltilmiş etiketler yok")
def test_no_test_frame_in_training_set():
    split = pd.read_csv(ROOT / "data/meta/split.csv").set_index("image_id").split
    test = set(json.loads((SOURCE.parent / "trap_test.json").read_text(encoding="utf-8"))["kareler"])
    lists = {s: [Path(l).stem for l in (ROOT / f"data/yolo/trap_v2/{s}.txt").read_text(encoding="utf-8").splitlines() if l] for s in ("train", "val")}
    assert not set(lists["train"]) & set(lists["val"])
    for s, ids in lists.items():
        assert ids and not set(ids) & test and all(split[i] == s for i in ids)


def test_threshold_prefers_best_f1_then_lower_value():
    truth = {"a": BOS | {"kokarca": [[0, 0, 100, 100]]}}
    preds = {"a": [[0, 0, 100, 100, 0.62], [400, 400, 500, 500, 0.33]]}
    thr, curve = best_threshold(truth, preds)
    assert thr == 0.35 and len(curve) == 15  # 0,35-0,60 arası kusursuz; en düşüğü seçilir
