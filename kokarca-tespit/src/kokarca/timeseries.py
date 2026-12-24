"""Tuzak görüntülerinden sayım zaman serisi (ORD-01 tuzağı, SİMÜLE zaman damgaları).

Yapışkan tuzakta böcekler birikir; bu yüzden bir karedeki sayı "o ana kadar yakalanan" toplamdır.
"Yeni yakalanan" = ardışık günlük medyan sayım farkının pozitif kısmı (tuzak temizlenince sıfırlanır).

  python -m kokarca.timeseries           -> data/interim/trap_counts.csv (kare bazında)
                                            outputs/trap_daily_ORD-01.csv  (günlük)
"""
from __future__ import annotations

import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import INTERIM, OUTPUTS
from .dataset import IMAGES, load_inventory
from .infer import engine, imread, summarize


def count_frames(conf: float | None = None, classify: bool = True) -> pd.DataFrame:
    inv = load_inventory()
    trap = inv[inv.kind == "trap"].copy()
    eng = engine()
    rows = []
    for k, r in enumerate(trap.itertuples(), 1):
        dets, info = eng.detect(imread(IMAGES / f"{r.image_id}.jpg"), conf=conf, classify=classify)
        s = summarize(dets)
        rows.append({"image_id": r.image_id, "trap_id": r.trap_id, "timestamp": r.timestamp, "condition": r.condition,
                     **{f"n_{c}": v for c, v in s["counts"].items()}, "kokarca_total": s["kokarca_total"],
                     "ms": info["total_ms"]})
        if k % 50 == 0:
            print(f"[sayım] {k}/{len(trap)}", flush=True)
    df = pd.DataFrame(rows).sort_values("timestamp")
    df["model"] = eng.det_path.stem
    df.to_csv(INTERIM / "trap_counts.csv", index=False)
    return df


def daily(df: pd.DataFrame | None = None) -> pd.DataFrame:
    df = df if df is not None else pd.read_csv(INTERIM / "trap_counts.csv")
    df["date"] = pd.to_datetime(df.timestamp).dt.date
    g = df.groupby("date").agg(halys_on_trap=("n_halyomorpha_halys", "median"),
                               green_on_trap=("n_palomena_prasina", "median"),
                               other_on_trap=("n_diger_bocek", "median"),
                               frames=("image_id", "count")).reset_index()
    g["date"] = pd.to_datetime(g.date)
    full = pd.DataFrame({"date": pd.date_range(g.date.min(), g.date.max())})
    g = full.merge(g, on="date", how="left")
    g["halys_on_trap"] = g.halys_on_trap.interpolate().round()
    diff = g.halys_on_trap.diff()
    # büyük düşüş = tuzak temizlendi / değişti -> yeni yakalanan o günkü sayı
    g["new_halys"] = diff.where(diff >= 0, g.halys_on_trap).fillna(0).clip(lower=0)
    g["new_halys_7d"] = g.new_halys.rolling(7, min_periods=1).sum()
    g["trap_id"] = "ORD-01"
    g["source"] = "görüntü sayımı (simüle tarih)"
    g.to_csv(OUTPUTS / "trap_daily_ORD-01.csv", index=False)
    print(f"[seri] {len(g)} gün, toplam yeni H. halys ≈ {int(g.new_halys.sum())}")
    return g


if __name__ == "__main__":
    daily(count_frames())
