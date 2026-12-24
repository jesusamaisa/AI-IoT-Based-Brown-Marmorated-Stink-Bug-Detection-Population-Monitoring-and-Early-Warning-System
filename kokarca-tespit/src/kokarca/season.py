"""Gerçek hava verisinden (2023–2025, Open-Meteo) yılın her günü için ortalama kuşak ve sıcaklık.

"Bugün" ekranı bunu kullanır: internet gerekmeden "bu ilçede yılın bu gününde böcek genellikle hangi evrede" sorusunu yanıtlar.
Bugünün hava durumu DEĞİLDİR; üç yılın ortalamasıdır.   python -m kokarca.season -> outputs/season_normals.json
"""
from __future__ import annotations

import json

if __package__ in (None, ""):
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import OUTPUTS, cfg
from .risk import load_weather

EMERGE = 148 / 537.6  # kışlaktan çıkış (risk.py simulate_trap ile aynı 148 gün-derece)


def build() -> dict:
    places, years = [], set()
    for t in cfg()["simulation"]["traps"]:
        w = load_weather(t["id"])
        years |= set(w.year)
        g = w[w.doy <= 365].groupby("doy")
        places.append({"id": t["id"], "name": t["name"], "lat": t["lat"], "lon": t["lon"],
                       "gen": [round(float(x), 3) for x in g.generation.mean()],
                       "t7": [round(float(x), 1) for x in g.tmean_7d.mean()]})
        assert len(places[-1]["gen"]) == 365, t["id"]
    return {"years": sorted(int(y) for y in years), "emerge": round(EMERGE, 3), "places": places}


if __name__ == "__main__":
    d = build()
    (OUTPUTS / "season_normals.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for p in d["places"]:
        print(p["id"], p["name"], "çıkış günü", next(i for i, x in enumerate(p["gen"]) if x >= EMERGE) + 1, "yıl sonu kuşak", p["gen"][-1])
    print(d["years"], (OUTPUTS / "season_normals.json").stat().st_size // 1024, "KB")
