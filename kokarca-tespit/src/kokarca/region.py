"""Bölge karşılaştırması: Batı Karadeniz (Düzce–Sakarya) ve Doğu Karadeniz (Ordu–Giresun–Trabzon).

Gerçek veriye dayanır:
  * Open-Meteo günlük sıcaklık -> gün-derece, kuşak tarihleri (her tuzak konumu, 2023–2025)
  * iNaturalist il bazlı gözlemler (data/external/region_observations.csv) -> yayılma eğilimi
  * GBIF (Batı Karadeniz sınır kutusu) -> ek gözlemler

  python -m kokarca.region
Çıktılar: outputs/region_phenology.csv, outputs/region_summary.json,
          figures/region_degree_days.png, figures/region_observations.png
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import EXTERNAL, FIGURES, OUTPUTS, cfg
from .risk import DD_GEN, load_weather

FOCUS = ["DUZ-01", "DUZ-02", "DUZ-03", "SAK-01", "SAK-02", "SAK-03"]
WEST_BBOX = (40.4, 29.9, 41.7, 32.6)  # swlat, swlng, nelat, nelng


def phenology() -> pd.DataFrame:
    rows = []
    for t in cfg()["simulation"]["traps"]:
        w = load_weather(t["id"])
        for y, g in w.groupby("year"):
            g = g.sort_values("date")

            def first_date(th):
                hit = g[g.cum_dd >= th]
                return hit.date.iloc[0].strftime("%m-%d") if len(hit) else None

            summer = g[g.date.dt.month.isin([6, 7, 8])]
            rows.append({"trap_id": t["id"], "trap_name": t["name"], "region": t.get("region", ""), "year": int(y),
                         "dd_total": round(float(g.cum_dd.max()), 1),
                         "generations": round(float(g.cum_dd.max() / DD_GEN), 2),
                         "emergence_148dd": first_date(148),          # kışlaktan çıkış (yaklaşık)
                         "gen1_date": first_date(DD_GEN),
                         "gen2_date": first_date(2 * DD_GEN),
                         "summer_tmean": round(float(summer.temperature_2m_mean.mean()), 1),
                         "summer_rain_mm": round(float(summer.precipitation_sum.sum()), 0)})
    df = pd.DataFrame(rows)
    df.to_csv(OUTPUTS / "region_phenology.csv", index=False)
    return df


def observations() -> pd.DataFrame:
    p = EXTERNAL / "region_observations.csv"
    obs = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["province", "species", "date"])
    obs["year"] = pd.to_datetime(obs.date, errors="coerce").dt.year
    return obs


def summary(ph: pd.DataFrame, obs: pd.DataFrame) -> dict:
    def mean_doy(s):
        d = pd.to_datetime("2025-" + s.dropna(), errors="coerce")
        return None if d.empty else pd.Timestamp("2025-01-01") + pd.Timedelta(days=float(d.dt.dayofyear.mean()) - 1)

    out = {"regions": {}}
    for reg, g in ph.groupby("region"):
        out["regions"][reg] = {
            "traps": sorted(g.trap_id.unique().tolist()),
            "dd_total_mean": round(float(g.dd_total.mean()), 0),
            "generations_mean": round(float(g.generations.mean()), 2),
            "gen1_date_mean": (mean_doy(g.gen1_date).strftime("%d.%m") if mean_doy(g.gen1_date) is not None else None),
            "summer_tmean": round(float(g.summer_tmean.mean()), 1),
        }
    hh = obs[obs.species == "Halyomorpha halys"]
    out["inat_halys_by_province"] = {k: int(v) for k, v in hh.groupby("province").size().items()}
    out["inat_halys_by_year_west"] = {int(k): int(v) for k, v in hh.groupby("year").size().items() if not np.isnan(k)}
    out["inat_total"] = int(len(obs))
    gb = pd.read_csv(EXTERNAL / "gbif_occurrences.csv")
    s, w_, n, e = WEST_BBOX
    gw = gb[gb.lat.between(s, n) & gb.lon.between(w_, e) & (gb.species == "Halyomorpha halys")]
    out["gbif_halys_west_by_year"] = {int(k): int(v) for k, v in gw.groupby("year").size().items()}
    out["duzce_inat_halys"] = int(out["inat_halys_by_province"].get("Düzce", 0))
    (OUTPUTS / "region_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def figures(ph: pd.DataFrame, obs: pd.DataFrame) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # 1) 2025 birikmiş gün-derece eğrileri
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.5, 1]})
    cols = {"DUZ-01": "#7b1fa2", "DUZ-02": "#ab47bc", "SAK-01": "#1565c0", "SAK-03": "#42a5f5",
            "ORD-01": "#e07a1f", "TRB-01": "#8d6e63", "SAM-01": "#9e9d24"}
    for tid, c in cols.items():
        w = load_weather(tid)
        w = w[w.year == 2025]
        name = next(t["name"] for t in cfg()["simulation"]["traps"] if t["id"] == tid)
        ax[0].plot(w.date, w.cum_dd, color=c, lw=2.4 if tid in ("DUZ-01", "SAK-01", "ORD-01") else 1.2, label=name)
    for k in (1, 2):
        ax[0].axhline(k * DD_GEN, ls="--", c="gray", lw=0.8)
        ax[0].text(pd.Timestamp("2025-01-10"), k * DD_GEN + 20, f"{k}. kuşak ({k * DD_GEN:.0f} GD)", fontsize=8, color="gray")
    ax[0].set_title("2025 birikmiş gün-derece (Open-Meteo, gerçek)", fontsize=11)
    ax[0].set_ylabel("Gün-derece (14,17 °C üstü)")
    ax[0].legend(fontsize=8, frameon=False)
    # 2) 1. kuşak tarihi: bölge x yıl
    ph2 = ph.copy()
    ph2["gen1_doy"] = pd.to_datetime("2025-" + ph2.gen1_date, errors="coerce").dt.dayofyear
    piv = ph2.groupby(["region", "year"]).gen1_doy.mean().unstack(0)
    order = [r for r in ["Batı Karadeniz", "Orta Karadeniz", "Doğu Karadeniz"] if r in piv.columns]
    rc = {"Batı Karadeniz": "#7b1fa2", "Orta Karadeniz": "#9e9d24", "Doğu Karadeniz": "#e07a1f"}
    xs = np.arange(len(piv.index))
    for i, r in enumerate(order):
        ax[1].bar(xs + (i - 1) * 0.27, piv[r], 0.27, color=rc[r], label=r)
    ax[1].set_xticks(xs, piv.index.astype(int))
    lo = np.nanmin(piv.values) - 12
    ax[1].set_ylim(lo, np.nanmax(piv.values) + 8)
    ticks = np.arange(int(lo // 10 * 10), int(np.nanmax(piv.values)) + 10, 10)
    ax[1].set_yticks(ticks, [(pd.Timestamp("2025-01-01") + pd.Timedelta(days=int(d) - 1)).strftime("%d.%m") for d in ticks])
    ax[1].set_title("1. kuşak erginlerinin ortalama tarihi", fontsize=11)
    ax[1].legend(fontsize=8, frameon=False)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURES / "region_degree_days.png", dpi=160)
    plt.close(fig)

    # 3) il bazında yıllara göre H. halys gözlemi
    hh = obs[(obs.species == "Halyomorpha halys") & obs.year.notna()]
    piv = hh.groupby(["year", "province"]).size().unstack(fill_value=0)
    for p in ["Düzce", "Sakarya", "Kocaeli", "Zonguldak", "Bartın", "Bolu"]:
        if p not in piv.columns:
            piv[p] = 0
    piv = piv[["Sakarya", "Kocaeli", "Düzce", "Zonguldak", "Bartın", "Bolu"]].sort_index()
    fig, ax = plt.subplots(figsize=(8.5, 4))
    bottom = np.zeros(len(piv))
    pc = {"Sakarya": "#1565c0", "Kocaeli": "#90caf9", "Düzce": "#7b1fa2", "Zonguldak": "#8d6e63", "Bartın": "#bcaaa4", "Bolu": "#c5e1a5"}
    for p in piv.columns:
        ax.bar(piv.index.astype(int).astype(str), piv[p], bottom=bottom, color=pc[p], label=f"{p} ({int(piv[p].sum())})")
        bottom += piv[p].values
    ax.set_ylabel("Kahverengi kokarca gözlemi")
    ax.set_title("Batı Karadeniz'de iNaturalist kahverengi kokarca gözlemleri (il bazında)", fontsize=11)
    ax.legend(fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURES / "region_observations.png", dpi=160)
    plt.close(fig)


def run() -> dict:
    ph = phenology()
    obs = observations()
    s = summary(ph, obs)
    figures(ph, obs)
    print(json.dumps(s["regions"], ensure_ascii=False, indent=1))
    print("[bölge] il bazında iNat H. halys:", s["inat_halys_by_province"])
    return s


if __name__ == "__main__":
    run()
