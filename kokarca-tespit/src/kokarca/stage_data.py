"""Yumurta ve nimf fotoğrafları: iNaturalist'te topluluğun "Life Stage" ile işaretlediği, CC lisanslı gözlemler.

  python -m kokarca.stage_data fetch      # data/external/inat_stage/<sınıf>/ + attribution.csv
  python -m kokarca.stage_data annotate   # eldeki iNat fotoğraflarının evresini öğren -> stage_of_existing.csv
"""
from __future__ import annotations

import csv
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import EXTERNAL
from .download import INAT_API, LICENSES, _get

OUT = EXTERNAL / "inat_stage"
STAGE = {2: "ergin", 5: "nimf", 7: "yumurta"}
TAXA = {"halyomorpha_halys": "Halyomorpha halys", "palomena_prasina": "Palomena prasina", "nezara_viridula": "Nezara viridula"}
QUOTA = {7: 230, 5: 260}


def fetch() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    old = pd.read_csv(EXTERNAL / "inat" / "attribution.csv")
    known = set(old.observation_url)  # aynı gözlem iki veri kümesine birden girmesin
    meta = OUT / "attribution.csv"
    rows = pd.read_csv(meta).to_dict("records") if meta.exists() else []
    known |= {r["observation_url"] for r in rows}
    jobs = []
    for cls, taxon in TAXA.items():
        (OUT / cls).mkdir(exist_ok=True)
        for val, quota in QUOTA.items():
            have, page = sum(r["class"] == cls and r["stage"] == STAGE[val] for r in rows), 1
            while have < quota and page <= 8:
                res = _get(INAT_API, {"taxon_name": taxon, "quality_grade": "research", "photos": "true", "photo_license": LICENSES,
                                      "term_id": 1, "term_value_id": val, "per_page": 100, "page": page, "order_by": "votes"}).json()["results"]
                for o in res:
                    url = f"https://www.inaturalist.org/observations/{o['id']}"
                    ph = (o.get("photos") or [None])[0]
                    if have >= quota or url in known or not ph or not ph.get("license_code"):
                        continue
                    known.add(url)
                    have += 1
                    jobs.append((ph["url"].replace("square", "medium"), {
                        "photo_id": ph["id"], "class": cls, "taxon": taxon, "stage": STAGE[val], "file": f"inat_{ph['id']}.jpg",
                        "license": ph["license_code"], "attribution": ph.get("attribution", ""), "observation_url": url}))
                if len(res) < 100:
                    break
                page += 1
                time.sleep(1)
            print(cls, STAGE[val], have, flush=True)

    def get(job):
        url, r = job
        try:
            p = OUT / r["class"] / r["file"]
            if not p.exists() or p.stat().st_size < 1000:  # yarıda kalan indirme kaldığı yerden sürer
                p.write_bytes(_get(url, timeout=60).content)
            return r
        except Exception as e:  # noqa: BLE001
            print("  atlandı", r["photo_id"], e)
            return None
    with ThreadPoolExecutor(4) as ex:
        rows += [r for r in ex.map(get, jobs) if r]
    pd.DataFrame(rows).to_csv(meta, index=False, quoting=csv.QUOTE_MINIMAL)
    print("[evre] toplam", len(rows))


def annotate() -> None:
    old = pd.read_csv(EXTERNAL / "inat" / "attribution.csv")
    old = old[old["class"].isin(TAXA)]
    ids = [u.rsplit("/", 1)[1] for u in old.observation_url]
    stage = {}
    for i in range(0, len(ids), 150):
        for o in _get(INAT_API, {"id": ",".join(ids[i:i + 150]), "per_page": 200}).json()["results"]:
            vals = {a["controlled_value_id"] for a in o.get("annotations", []) if a["controlled_attribute_id"] == 1}
            stage[str(o["id"])] = STAGE.get(next(iter(vals)), "") if len(vals) == 1 else ""
        time.sleep(1)
    old = old.assign(stage=[stage.get(i, "") for i in ids])[["file", "class", "stage"]]
    OUT.mkdir(parents=True, exist_ok=True)
    old.to_csv(OUT / "stage_of_existing.csv", index=False)
    print(old.groupby(["class", "stage"]).size().to_string())


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    {"fetch": fetch, "annotate": annotate}.get(c, lambda: print(__doc__))()
