"""Açık veri kaynaklarından ek veri indirme.

Kaynaklar (hepsi anahtarsız, herkese açık API):
  * iNaturalist  - araştırma düzeyinde (research grade), CC lisanslı tür fotoğrafları
                   -> tür sınıflandırıcısı için (data/external/inat/<sınıf>/...)
  * GBIF         - Türkiye ve çevresindeki gerçek gözlem kayıtları (konum + tarih)
                   -> risk haritası için (data/external/gbif_occurrences.csv)
  * Open-Meteo   - tarihsel günlük hava verisi (simüle tuzak konumları için)
                   -> gün-derece ve bulanık risk (data/external/weather/<tuzak>.csv)

Kullanım:
    python -m kokarca.download inat --per-class 450
    python -m kokarca.download gbif
    python -m kokarca.download weather
    python -m kokarca.download region     # Düzce, Sakarya ve komşu illerdeki iNaturalist gözlemleri
    python -m kokarca.download all
"""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import requests

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import EXTERNAL, cfg

UA = {"User-Agent": "kokarca-tespit-egitim-projesi/0.1 (academic, non-commercial)"}
INAT_API = "https://api.inaturalist.org/v1/observations"

# sınıf -> [(takson adı, kota oranı)]
INAT_TAXA: dict[str, list[tuple[str, float]]] = {
    "halyomorpha_halys": [("Halyomorpha halys", 1.0)],
    "palomena_prasina": [("Palomena prasina", 1.0)],
    "nezara_viridula": [("Nezara viridula", 1.0)],
    # Diğer böcek: kokarcaya benzeyen zararsız türler + tuzakta sık görülen + faydalı böcekler
    "diger_bocek": [
        ("Rhaphigaster nebulosa", 0.22),    # en sık karıştırılan benzer tür
        ("Pentatoma rufipes", 0.14),
        ("Dolycoris baccarum", 0.14),
        ("Coccinella septempunctata", 0.12),  # faydalı: uğur böceği
        ("Chrysoperla carnea", 0.10),        # faydalı: yeşil kanatlı
        ("Musca domestica", 0.10),           # tuzakta sık sinek
        ("Trissolcus japonicus", 0.08),      # faydalı: samuray arısı
        ("Vespula germanica", 0.10),
    ],
}
LICENSES = "cc0,cc-by,cc-by-nc,cc-by-sa,cc-by-nc-sa"


def _get(url, params=None, retries=4, timeout=30):
    for i in range(retries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
            if r.status_code == 429:
                time.sleep(5 * (i + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i == retries - 1:
                raise
            time.sleep(2 * (i + 1))


def inat(per_class: int = 450, size: str = "medium") -> None:
    out_root = EXTERNAL / "inat"
    out_root.mkdir(parents=True, exist_ok=True)
    meta_path = out_root / "attribution.csv"
    seen = set()
    rows = []
    if meta_path.exists():
        with open(meta_path, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            seen = {r["photo_id"] for r in rows}
    for cls, taxa in INAT_TAXA.items():
        cdir = out_root / cls
        cdir.mkdir(exist_ok=True)
        for taxon, frac in taxa:
            quota = max(10, int(per_class * frac))
            have = sum(1 for r in rows if r["taxon"] == taxon)
            page = 1
            while have < quota and page <= 10:
                r = _get(INAT_API, {
                    "taxon_name": taxon, "quality_grade": "research", "photos": "true",
                    "photo_license": LICENSES, "per_page": 100, "page": page, "order_by": "votes",
                })
                res = r.json().get("results", [])
                if not res:
                    break
                for obs in res:
                    if have >= quota:
                        break
                    if not obs.get("photos"):
                        continue
                    ph = obs["photos"][0]
                    pid = str(ph["id"])
                    lic = ph.get("license_code")
                    if pid in seen or not lic:
                        continue
                    url = ph["url"].replace("square", size)
                    fn = cdir / f"inat_{pid}.jpg"
                    try:
                        img = _get(url, timeout=60).content
                    except Exception as e:  # noqa: BLE001
                        print("  atlandı", pid, e)
                        continue
                    fn.write_bytes(img)
                    loc = (obs.get("location") or ",").split(",")
                    rows.append({
                        "photo_id": pid, "class": cls, "taxon": taxon, "file": fn.name,
                        "license": lic, "attribution": ph.get("attribution", ""),
                        "observation_url": f"https://www.inaturalist.org/observations/{obs['id']}",
                        "observed_on": obs.get("observed_on") or "", "lat": loc[0], "lon": loc[1] if len(loc) > 1 else "",
                        "place": obs.get("place_guess") or "",
                    })
                    seen.add(pid)
                    have += 1
                    time.sleep(0.25)
                page += 1
                time.sleep(1.0)
            print(f"[inat] {cls:18s} {taxon:28s} {have}/{quota}", flush=True)
            _write_csv(meta_path, rows)
    _write_csv(meta_path, rows)


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


GBIF_SPECIES = ["Halyomorpha halys", "Palomena prasina", "Nezara viridula"]
GBIF_COUNTRIES = ["TR", "GE", "BG", "GR"]


def gbif() -> None:
    rows = []
    for sp in GBIF_SPECIES:
        key = _get("https://api.gbif.org/v1/species/match", {"name": sp}).json().get("usageKey")
        for cc in GBIF_COUNTRIES:
            offset = 0
            while True:
                d = _get("https://api.gbif.org/v1/occurrence/search", {
                    "taxonKey": key, "country": cc, "hasCoordinate": "true",
                    "hasGeospatialIssue": "false", "limit": 300, "offset": offset}).json()
                for o in d.get("results", []):
                    rows.append({
                        "species": sp, "country": cc, "lat": o.get("decimalLatitude"),
                        "lon": o.get("decimalLongitude"), "date": (o.get("eventDate") or "")[:10],
                        "year": o.get("year"), "month": o.get("month"),
                        "locality": o.get("locality") or o.get("stateProvince") or "",
                        "dataset": o.get("datasetName") or o.get("publisher") or "",
                        "gbif_id": o.get("key"), "license": o.get("license", ""),
                    })
                offset += 300
                if d.get("endOfRecords", True) or offset >= 3000:
                    break
                time.sleep(0.3)
            print(f"[gbif] {sp} {cc}: toplam {sum(1 for r in rows if r['species']==sp and r['country']==cc)}", flush=True)
    _write_csv(EXTERNAL / "gbif_occurrences.csv", rows)
    print(f"[gbif] {len(rows)} kayıt -> gbif_occurrences.csv")


def weather(start: str = "2023-01-01", end: str = "2025-12-31", force: bool = False) -> None:
    wdir = EXTERNAL / "weather"
    wdir.mkdir(exist_ok=True)
    daily = ("temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
             "relative_humidity_2m_mean,precipitation_sum,wind_speed_10m_max,sunshine_duration")
    for t in cfg()["simulation"]["traps"]:
        if (wdir / f"{t['id']}.csv").exists() and not force:
            continue
        d = _get("https://archive-api.open-meteo.com/v1/archive", {
            "latitude": t["lat"], "longitude": t["lon"], "start_date": start, "end_date": end,
            "daily": daily, "timezone": "Europe/Istanbul"}).json()["daily"]
        keys = list(d.keys())
        with open(wdir / f"{t['id']}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(keys)
            for i in range(len(d["time"])):
                w.writerow([d[k][i] for k in keys])
        print(f"[weather] {t['id']} {len(d['time'])} gün", flush=True)
        time.sleep(0.5)


# Batı Karadeniz (Düzce-Sakarya ve komşu iller): iNaturalist gözlemleri, il bazında.
# Fotoğraf indirilmez; yalnız tür, konum, tarih ve kalite düzeyi (gözlemci adı saklanmaz).
REGION_PROVINCES = ["Düzce", "Sakarya", "Zonguldak", "Bartın", "Bolu", "Kocaeli"]


def _inat_place(name: str) -> int | None:
    res = _get("https://api.inaturalist.org/v1/places/autocomplete", {"q": name}).json().get("results", [])
    for p in res:  # il düzeyi (admin_level 10) ve Türkiye'de olanı seç
        if p.get("admin_level") == 10 and (p.get("display_name") or "").endswith(", TR"):
            return p["id"]
    return None


# iNaturalist'te il kaydı bulunamazsa kaba sınır kutusu (swlat, swlng, nelat, nelng)
REGION_BBOX = {"Zonguldak": (41.05, 31.30, 41.60, 32.35)}


def region() -> None:
    rows = []
    for prov in REGION_PROVINCES:
        pid = _inat_place(prov)
        if pid is not None:
            where = {"place_id": pid}
        elif prov in REGION_BBOX:
            b = REGION_BBOX[prov]
            where = {"swlat": b[0], "swlng": b[1], "nelat": b[2], "nelng": b[3]}
        else:
            print(f"[region] {prov}: iNaturalist yer kaydı yok, atlandı")
            continue
        for sp in GBIF_SPECIES:
            page = 1
            while True:
                d = _get(INAT_API, {"taxon_name": sp, **where, "verifiable": "true", "per_page": 200,
                                    "page": page, "order_by": "observed_on"}).json()
                for o in d.get("results", []):
                    loc = (o.get("location") or ",").split(",")
                    rows.append({"province": prov, "species": sp, "lat": loc[0], "lon": loc[1],
                                 "date": o.get("observed_on") or "", "quality": o.get("quality_grade"),
                                 "obscured": bool(o.get("obscured")), "place": o.get("place_guess") or "",
                                 "url": f"https://www.inaturalist.org/observations/{o['id']}", "source": "iNaturalist"})
                if page * 200 >= d.get("total_results", 0):
                    break
                page += 1
                time.sleep(1.0)
            print(f"[region] {prov:9s} {sp:18s} {sum(1 for r in rows if r['province']==prov and r['species']==sp)}", flush=True)
            time.sleep(1.0)
    _write_csv(EXTERNAL / "region_observations.csv", rows)
    print(f"[region] {len(rows)} gözlem -> data/external/region_observations.csv")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["inat", "gbif", "weather", "region", "all"])
    ap.add_argument("--per-class", type=int, default=450)
    a = ap.parse_args()
    if a.what in ("weather", "all"):
        weather()
    if a.what in ("gbif", "all"):
        gbif()
    if a.what in ("region", "all"):
        region()
    if a.what in ("inat", "all"):
        inat(a.per_class)


if __name__ == "__main__":
    main()
