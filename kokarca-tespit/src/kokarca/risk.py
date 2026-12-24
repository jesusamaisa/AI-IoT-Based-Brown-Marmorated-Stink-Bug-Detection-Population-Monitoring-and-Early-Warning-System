"""Popülasyon/risk modülü: gün-derece, bulanık mantık risk skoru, haftalık tahmin, harita.

Biyolojik temel (Nielsen vd., 2008; Halyomorpha halys):
  * alt gelişme eşiği 14.17 °C, üst eşik 35.76 °C
  * yumurtadan erginliğe ~537.6 gün-derece (GD)
  * kışlaktan çıkan erginlerin yumurtlamaya başlaması ~148 GD sonra

Gerçek veri:   Open-Meteo 2025 günlük hava verisi (5 konum), GBIF gözlem noktaları
Simüle veri:   ORD-01 dışındaki tuzakların sayımları (hava verisine bağlı fenoloji modeli + Poisson gürültü)
               ORD-01: tuzak görüntülerinden model sayımı (tarihleri simüle)

  python -m kokarca.risk        -> outputs/risk_daily.csv, outputs/forecast_*.csv, outputs/risk_map.html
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

T_LOW, T_UP = 14.17, 35.76
DD_GEN = 537.6


# --------------------------------------------------------------------------- gün-derece
def degree_days(tmin: pd.Series, tmax: pd.Series) -> pd.Series:
    """Yatay kesmeli ortalama yöntemi (basit, tarımsal uyarı sistemlerinde yaygın)."""
    tmx = tmax.clip(upper=T_UP)
    tmn = tmin.clip(lower=T_LOW)
    return ((tmx + tmn) / 2 - T_LOW).clip(lower=0)


def load_weather(trap_id: str) -> pd.DataFrame:
    w = pd.read_csv(EXTERNAL / "weather" / f"{trap_id}.csv", parse_dates=["time"]).rename(columns={"time": "date"})
    w["dd"] = degree_days(w.temperature_2m_min, w.temperature_2m_max)
    w["year"] = w.date.dt.year
    w["cum_dd"] = w.groupby("year").dd.cumsum()   # her yıl 1 Ocak'ta sıfırlanır
    w["generation"] = w.cum_dd / DD_GEN
    w["tmean_7d"] = w.temperature_2m_mean.rolling(7, min_periods=1).mean()
    w["rh_7d"] = w.relative_humidity_2m_mean.rolling(7, min_periods=1).mean()
    w["rain_7d"] = w.precipitation_sum.rolling(7, min_periods=1).sum()
    w["doy"] = w.date.dt.dayofyear
    return w


# --------------------------------------------------------------------------- sentetik tuzak
def simulate_trap(w: pd.DataFrame, base: float, seed: int) -> pd.Series:
    """Günlük beklenen yakalanma: GD'ye bağlı ergin çıkışı + sonbahar kışlağa göç tepe noktası
    + sıcaklık aktivitesi. Poisson gürültüsü ile örneklenir."""
    rng = np.random.default_rng(seed)
    gen = w.cum_dd / DD_GEN
    emergence = 1 / (1 + np.exp(-(w.cum_dd - 148) / 40))                 # kışlaktan çıkış
    new_gen = 1 / (1 + np.exp(-(gen - 1.0) / 0.12))                      # 1. kuşak erginleri
    autumn = np.exp(-((w.doy - 262) / 22) ** 2)                           # eylül göçü (kümelenme)
    activity = 1 / (1 + np.exp(-(w.temperature_2m_max - 18) / 2.0))       # soğukta uçuş azalır
    rainy = np.where(w.precipitation_sum > 8, 0.5, 1.0)
    lam = base * activity * rainy * (0.15 * emergence + 0.55 * new_gen + 1.3 * autumn * emergence)
    lam = lam.where((w.doy >= 100) & (w.doy <= 320), 0)
    return pd.Series(rng.poisson(lam.clip(lower=0)), index=w.index)


# --------------------------------------------------------------------------- bulanık mantık
def fuzzy_system():
    import skfuzzy as fuzz
    from skfuzzy import control as ctrl

    trap = ctrl.Antecedent(np.arange(0, 81, 1), "tuzak")          # son 7 gün yeni H. halys
    gen = ctrl.Antecedent(np.arange(0, 3.01, 0.01), "kusak")       # birikmiş GD / 537.6
    temp = ctrl.Antecedent(np.arange(0, 36, 0.5), "sicaklik")      # 7 günlük ortalama
    risk = ctrl.Consequent(np.arange(0, 101, 1), "risk")

    trap["az"] = fuzz.trapmf(trap.universe, [0, 0, 3, 10])
    trap["orta"] = fuzz.trimf(trap.universe, [5, 15, 30])
    trap["cok"] = fuzz.trapmf(trap.universe, [20, 35, 80, 80])
    gen["kislak"] = fuzz.trapmf(gen.universe, [0, 0, 0.15, 0.4])
    gen["ilk"] = fuzz.trimf(gen.universe, [0.2, 0.7, 1.1])
    gen["ergin"] = fuzz.trapmf(gen.universe, [0.9, 1.3, 3, 3])
    temp["soguk"] = fuzz.trapmf(temp.universe, [0, 0, 12, 17])
    temp["ilik"] = fuzz.trimf(temp.universe, [14, 20, 25])
    temp["sicak"] = fuzz.trapmf(temp.universe, [22, 27, 36, 36])
    risk["dusuk"] = fuzz.trapmf(risk.universe, [0, 0, 20, 40])
    risk["orta"] = fuzz.trimf(risk.universe, [30, 50, 70])
    risk["yuksek"] = fuzz.trapmf(risk.universe, [60, 80, 100, 100])

    R = ctrl.Rule
    rules = [
        R(trap["cok"], risk["yuksek"]),
        R(trap["orta"] & gen["ergin"], risk["yuksek"]),
        R(trap["orta"] & gen["ilk"], risk["orta"]),
        R(trap["orta"] & temp["soguk"], risk["orta"]),
        R(trap["orta"] & gen["kislak"], risk["orta"]),  # bu kural yokken ilkbaharda 10-20 kokarcada hiçbir kural çalışmıyor, risk 0 çıkıyordu
        R(trap["az"] & gen["ergin"] & temp["sicak"], risk["orta"]),
        R(trap["az"] & gen["ergin"] & temp["ilik"], risk["orta"]),
        R(trap["az"] & gen["ilk"], risk["dusuk"]),
        R(trap["az"] & gen["kislak"], risk["dusuk"]),
        R(trap["az"] & temp["soguk"], risk["dusuk"]),
        R(gen["kislak"] & temp["soguk"], risk["dusuk"]),
    ]
    sim = ctrl.ControlSystemSimulation(ctrl.ControlSystem(rules))
    return sim, {"tuzak": trap, "kusak": gen, "sicaklik": temp, "risk": risk}, rules


def fuzzy_risk(new7: float, generation: float, tmean7: float, _cache={}) -> float:
    if "sim" not in _cache:
        _cache["sim"] = fuzzy_system()[0]
    sim = _cache["sim"]
    sim.input["tuzak"] = float(np.clip(new7, 0, 80))
    sim.input["kusak"] = float(np.clip(generation, 0, 3))
    sim.input["sicaklik"] = float(np.clip(tmean7, 0, 35.5))
    try:
        sim.compute()
        return float(sim.output["risk"])
    except Exception:  # noqa: BLE001  (hiç kural ateşlenmezse)
        return 0.0


def risk_label(x: float) -> str:
    return "yüksek" if x >= 60 else "orta" if x >= 35 else "düşük"


def plot_membership() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    _, vars_, _ = fuzzy_system()
    fig, axs = plt.subplots(2, 2, figsize=(10, 6.5))
    titles = {"tuzak": "Son 7 gün yeni yakalanan (adet)", "kusak": "Kuşak (birikmiş GD / 537.6)",
              "sicaklik": "7 günlük ort. sıcaklık (°C)", "risk": "Risk skoru (çıktı)"}
    for ax, (k, v) in zip(axs.ravel(), vars_.items()):
        for term, mf in v.terms.items():
            ax.plot(v.universe, mf.mf, lw=2, label=term)
        ax.set_title(titles[k], fontsize=10)
        ax.set_ylim(0, 1.05)
        ax.legend(fontsize=8, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Bulanık risk sistemi üyelik fonksiyonları", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIGURES / "fuzzy_membership.png", dpi=160)
    plt.close(fig)


# --------------------------------------------------------------------------- günlük tablo
def build_daily() -> pd.DataFrame:
    traps = cfg()["simulation"]["traps"]
    s0, s1 = pd.Timestamp(cfg()["simulation"]["season_start"]), pd.Timestamp(cfg()["simulation"]["season_end"])
    real_path = OUTPUTS / "trap_daily_ORD-01.csv"
    real = pd.read_csv(real_path, parse_dates=["date"]) if real_path.exists() else None
    out = []
    for k, t in enumerate(traps):
        w = load_weather(t["id"])
        # rakım arttıkça yoğunluk azalır (varsayım); pressure = bölgesel yoğunluk;
        # growth = istila katsayısı (Batı Karadeniz'de istila yeni -> 2023'ten 2025'e hızlı artış)
        base = 6.0 * np.exp(-t["elevation"] / 800) * t.get("pressure", 1.0)
        growth = dict(zip([2023, 2024, 2025], t.get("growth", [1.0, 1.0, 1.0])))
        base = base * w.year.map(growth).fillna(1.0)
        w["new_halys"] = simulate_trap(w, base, seed=100 + k)
        w["source"] = "sentetik (hava verisine bağlı model)"
        if t["id"] == "ORD-01" and real is not None:
            w = w.merge(real[["date", "new_halys"]].rename(columns={"new_halys": "real_new"}), on="date", how="left")
            m = w.real_new.notna()
            w.loc[m, "new_halys"] = w.loc[m, "real_new"]
            w.loc[m, "source"] = "görüntü sayımı (simüle tarih)"
            w = w.drop(columns="real_new")
        # her yıl için aynı sezon penceresi (tahmin modeli önceki yıllarla eğitilir)
        md0, md1 = (s0 - pd.Timedelta(days=30)).strftime("%m-%d"), s1.strftime("%m-%d")
        mmdd = w.date.dt.strftime("%m-%d")
        w = w[(mmdd >= md0) & (mmdd <= md1)].copy()
        w["new_7d"] = w.groupby("year").new_halys.transform(lambda s: s.rolling(7, min_periods=1).sum())
        w["risk"] = [fuzzy_risk(a, b, c) for a, b, c in zip(w.new_7d, w.generation, w.tmean_7d)]
        w["risk_label"] = w.risk.map(risk_label)
        w["trap_id"], w["trap_name"], w["lat"], w["lon"], w["elevation"] = t["id"], t["name"], t["lat"], t["lon"], t["elevation"]
        w["region"] = t.get("region", "")
        out.append(w)
    df = pd.concat(out, ignore_index=True)
    df.to_csv(OUTPUTS / "risk_daily.csv", index=False)
    print(f"[risk] {df.trap_id.nunique()} tuzak x {df.date.nunique()} gün ({sorted(df.year.unique())}) -> outputs/risk_daily.csv")
    return df


# --------------------------------------------------------------------------- tahmin (Proje 5)
FEATS = ["new_7d", "cum_dd", "generation", "tmean_7d", "rh_7d", "rain_7d", "doy", "temperature_2m_max",
         "elevation", "new_7d_lag7", "dd_7d"]


def forecast(df: pd.DataFrame | None = None) -> dict:
    """Önümüzdeki 7 günde yakalanacak H. halys sayısını tahmin (XGBoost vs. naif/RF), zaman bazlı doğrulama."""
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error, r2_score
    from xgboost import XGBRegressor

    df = (df if df is not None else pd.read_csv(OUTPUTS / "risk_daily.csv", parse_dates=["date"])).copy()
    df = df.sort_values(["trap_id", "date"])
    g = df.groupby("trap_id")
    g = df.groupby(["trap_id", "year"])
    df["target"] = g.new_halys.transform(lambda s: s[::-1].rolling(7, min_periods=7).sum()[::-1].shift(-1))
    df["new_7d_lag7"] = g.new_7d.shift(7)
    df["dd_7d"] = g.dd.transform(lambda s: s.rolling(7, min_periods=1).sum())
    d = df.dropna(subset=["target", "new_7d_lag7"])
    test_year = int(d.year.max())
    tr, te = d[d.year < test_year], d[d.year == test_year]
    cut = pd.Timestamp(f"{test_year}-01-01")
    models = {
        "Naif (son 7 gün = sonraki 7 gün)": None,
        "Random Forest": RandomForestRegressor(300, min_samples_leaf=3, random_state=0, n_jobs=-1),
        "XGBoost": XGBRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.9,
                                colsample_bytree=0.9, random_state=0),
    }
    res, preds = {}, te[["date", "trap_id", "target"]].copy()
    for nm, m in models.items():
        if m is None:
            p = te.new_7d.values
        else:
            m.fit(tr[FEATS], tr.target)
            p = m.predict(te[FEATS]).clip(0)
        preds[nm] = p
        res[nm] = {"MAE": float(mean_absolute_error(te.target, p)), "R2": float(r2_score(te.target, p))}
    imp = dict(zip(FEATS, models["XGBoost"].feature_importances_.round(4).tolist()))
    preds.to_csv(OUTPUTS / "forecast_test_predictions.csv", index=False)
    out = {"metrics": res, "feature_importance": imp, "train_years": sorted(int(y) for y in tr.year.unique()), "test_year": test_year, "n_train": len(tr), "n_test": len(te)}
    (OUTPUTS / "forecast_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    import joblib
    joblib.dump(models["XGBoost"], OUTPUTS / "forecast_xgb.joblib")
    print("[tahmin]", json.dumps(res, ensure_ascii=False))
    return out


# --------------------------------------------------------------------------- harita (Proje 6)
def risk_map(df: pd.DataFrame | None = None, date: str | None = None) -> None:
    import folium
    from folium.plugins import HeatMap

    df = df if df is not None else pd.read_csv(OUTPUTS / "risk_daily.csv", parse_dates=["date"])
    df = df[df.year == df.year.max()]
    date = pd.Timestamp(date) if date else df.date.max() - pd.Timedelta(days=25)
    day = df[df.date == date]
    m = folium.Map(location=[41.0, 34.6], zoom_start=6, tiles="cartodbpositron")
    gb = pd.read_csv(EXTERNAL / "gbif_occurrences.csv").dropna(subset=["lat", "lon"])
    for sp, col in (("Halyomorpha halys", "#d35400"), ("Palomena prasina", "#27ae60"), ("Nezara viridula", "#16a085")):
        fg = folium.FeatureGroup(name=f"GBIF: {sp} (gerçek gözlem)")
        for r in gb[gb.species == sp].itertuples():
            folium.CircleMarker([r.lat, r.lon], radius=3, color=col, fill=True, fill_opacity=0.7, weight=0,
                                tooltip=f"{sp} · {r.date} · {r.locality}").add_to(fg)
        fg.add_to(m)
    ro = EXTERNAL / "region_observations.csv"
    if ro.exists():  # Batı Karadeniz il bazlı iNaturalist gözlemleri
        rg = pd.read_csv(ro).dropna(subset=["lat", "lon"])
        fg = folium.FeatureGroup(name="iNaturalist: Düzce–Sakarya ve komşu iller")
        for r in rg.itertuples():
            folium.CircleMarker([r.lat, r.lon], radius=4, color="#6a1b9a", fill=True, fill_opacity=0.8, weight=0,
                                tooltip=f"{r.species} · {r.date} · {r.province}").add_to(fg)
        fg.add_to(m)
    hh = gb[gb.species == "Halyomorpha halys"]
    HeatMap(hh[["lat", "lon"]].values.tolist(), name="H. halys yoğunluk (GBIF)", radius=18, blur=22,
            show=False).add_to(m)
    colors = {"düşük": "#2e7d32", "orta": "#f9a825", "yüksek": "#c62828"}
    fg = folium.FeatureGroup(name=f"Tuzaklar – risk ({date.date()})")
    for r in day.itertuples():
        folium.CircleMarker([r.lat, r.lon], radius=14, color="#222", weight=1, fill=True,
                            fill_color=colors[r.risk_label], fill_opacity=0.9,
                            popup=folium.Popup(f"<b>{r.trap_name}</b> ({r.trap_id})<br>Risk: {r.risk:.0f} – {r.risk_label}"
                                               f"<br>Son 7 gün: {r.new_7d:.0f} H. halys<br>Birikmiş GD: {r.cum_dd:.0f}"
                                               f"<br><i>{r.source}</i>", max_width=260)).add_to(fg)
    fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(str(OUTPUTS / "risk_map.html"))
    print("[harita] outputs/risk_map.html")


def plots(df: pd.DataFrame | None = None) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    df = df if df is not None else pd.read_csv(OUTPUTS / "risk_daily.csv", parse_dates=["date"])
    df = df[df.year == df.year.max()]
    fig, axs = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    for tid, g in df.groupby("trap_id"):
        lw = 2.4 if tid in ("ORD-01", "DUZ-01") else 1.1
        axs[0].plot(g.date, g.new_7d, lw=lw, label=tid)
        axs[1].plot(g.date, g.cum_dd, lw=lw, label=tid)
        axs[2].plot(g.date, g.risk, lw=lw, label=tid)
    axs[0].set_ylabel("Son 7 gün yeni\nH. halys")
    axs[1].set_ylabel("Birikmiş\ngün-derece")
    for gnum in (1, 2):
        axs[1].axhline(gnum * DD_GEN, ls="--", c="gray", lw=0.8)
        axs[1].text(df.date.min(), gnum * DD_GEN + 15, f"{gnum}. kuşak", fontsize=8, color="gray")
    axs[2].set_ylabel("Bulanık risk\n(0-100)")
    axs[2].axhspan(60, 100, color="#c62828", alpha=0.07)
    axs[2].axhspan(35, 60, color="#f9a825", alpha=0.07)
    axs[0].legend(ncol=6, fontsize=7, frameon=False)
    for ax in axs:
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Tuzak sayımları, gün-derece ve bulanık risk (ORD-01: görüntü sayımı, diğerleri sentetik)", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIGURES / "risk_timeseries.png", dpi=160)
    plt.close(fig)


def run() -> None:
    plot_membership()
    df = build_daily()
    forecast(df)
    risk_map(df)
    plots(df)


if __name__ == "__main__":
    run()
