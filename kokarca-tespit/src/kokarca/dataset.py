"""Veri envanteri, kopya/telif ayıklama ve simüle saha bilgisi.

Çıktılar:
  data/images/<image_id>.jpg       ASCII adlı, normalize kopyalar (ham veri değişmez)
  data/meta/images.csv             tüm görsellerin envanteri
  data/meta/excluded.csv           hariç tutulanlar ve nedeni

Kullanım:  python -m kokarca.dataset
"""
from __future__ import annotations

import hashlib
import shutil
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from PIL import Image

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DATA, META, cfg, list_images, raw_root

IMAGES = DATA / "images"
IMAGES.mkdir(parents=True, exist_ok=True)

# İnternet görsellerinden telif/filigran/“çoğaltılamaz” ibaresi taşıyanlar veya
# doğal fotoğraf olmayanlar (şema, ok işaretli anlatım) – elle incelendi.
WEB_EXCLUDE = {
    "labellama için hazır görseller": {
        "6": "Bigstock filigranı", "8": "CanStockPhoto filigranı", "10": "CanStockPhoto filigranı",
        "12": "Fotosearch filigranı", "16": "ticari logo/yazı"},
    "labellama için hazır görsel 2": {
        "8": "kolaj + 'courtesy' ibaresi", "12": "© fotoğrafçı ibaresi"},
    "labellama için hazır görsel 3": {
        "10": "Bugwood numarası", "11": "şema (evre tablosu)", "19": "fotoğrafçı ibaresi",
        "23": "'Courtesy of NPMA' ibaresi", "30": "anlatım okları", "31": "anlatım yazısı",
        "38": "anlatım okları", "39": "Bugwood numarası", "48": "'No Reproduction Permitted'",
        "49": "Alamy filigranı", "50": "Bugwood numarası", "53": "'Courtesy of NPMA' ibaresi",
        "54": "Dreamstime filigranı", "57": "'No Reproduction Permitted'",
        "59": "'No Reproduction Permitted'", "60": "'No Reproduction Permitted'",
        "63": "Bigstock filigranı", "64": "kurum logosu", "66": "Dreamstime filigranı",
        "67": "Dreamstime filigranı", "68": "el yazısı not", "71": "Dreamstime filigranı",
        "72": "anlatım okları", "73": "Bugwood numarası", "74": "iStock filigranı",
        "75": "fotoğrafçı ibaresi"},
}


def _md5(path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def _dhash(img: Image.Image, n: int = 8) -> int:
    g = np.asarray(img.convert("L").resize((n + 1, n)), dtype=np.int16)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def _hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def build_inventory() -> pd.DataFrame:
    c = cfg()
    src = c["raw_sources"]
    root = raw_root()
    jobs = [("trap", "night", src["trap_night"], "trap_night"),
            ("trap", "day", src["trap_day"], "trap_day"),
            ("closeup", "indoor", src["closeup"], "closeup")]
    for i, w in enumerate(src["web"], 1):
        jobs.append(("web", "mixed", w, f"web{i}"))

    rows, excluded = [], []
    hashes: list[tuple[int, str]] = []
    md5s: dict[str, str] = {}
    for kind, cond, rel, prefix in jobs:
        folder = root / rel
        for k, p in enumerate(list_images(folder), 1):
            md5 = _md5(p)
            if md5 in md5s:
                excluded.append({"source": rel, "file": p.name, "reason": f"birebir kopya: {md5s[md5]}"})
                continue
            if kind == "web" and p.stem in WEB_EXCLUDE.get(rel, {}):
                excluded.append({"source": rel, "file": p.name, "reason": WEB_EXCLUDE[rel][p.stem]})
                continue
            img = Image.open(p)
            img.load()
            dh = _dhash(img)
            if kind == "web":
                dup = next((iid for h, iid in hashes if _hamming(h, dh) <= 4), None)
                if dup:
                    excluded.append({"source": rel, "file": p.name, "reason": f"neredeyse kopya: {dup}"})
                    continue
            image_id = f"{prefix}_{k:04d}"
            dst = IMAGES / f"{image_id}.jpg"
            if not dst.exists():
                if p.suffix.lower() in (".jpg", ".jpeg") and img.mode == "RGB":
                    shutil.copy2(p, dst)
                else:
                    img.convert("RGB").save(dst, quality=95)
            md5s[md5] = image_id
            hashes.append((dh, image_id))
            arr = np.asarray(img.convert("L").resize((160, 120)), dtype=np.float32)
            rows.append({
                "image_id": image_id, "kind": kind, "condition": cond, "source_folder": rel,
                "source_file": p.name, "seq": k, "width": img.width, "height": img.height,
                "brightness": round(float(arr.mean()), 1), "md5": md5,
            })
    df = pd.DataFrame(rows)
    df = add_simulated_field_info(df)
    df.to_csv(META / "images.csv", index=False, encoding="utf-8")
    pd.DataFrame(excluded).to_csv(META / "excluded.csv", index=False, encoding="utf-8")
    print(f"[envanter] {len(df)} görsel, {len(excluded)} hariç tutuldu")
    print(df.groupby(["kind", "condition"]).size().to_string())
    return df


def add_simulated_field_info(df: pd.DataFrame) -> pd.DataFrame:
    """Tuzak görsellerine SİMÜLE zaman damgası ve tuzak kimliği atar.

    Gerçek çekim zamanı/konumu bilinmediğinden, görsel sırası (dosya numarası) korunarak
    sezon boyunca eşit aralıklarla yayılır: gündüz kareleri 10:00/15:00, gece kareleri 22:00/03:00.
    Tüm tuzak görselleri ORD-01 tuzağına atanır; diğer tuzaklar risk modülünde sentetik üretilir.
    """
    s = cfg()["simulation"]
    t0 = datetime.fromisoformat(s["season_start"])
    t1 = datetime.fromisoformat(s["season_end"])
    days = (t1 - t0).days + 1
    df["trap_id"] = ""
    df["timestamp"] = ""
    df["simulated"] = False
    for cond, hours in (("day", s["day_hours"]), ("night", s["night_hours"])):
        m = (df.kind == "trap") & (df.condition == cond)
        idx = df[m].sort_values("seq").index
        n = len(idx)
        for j, i in enumerate(idx):
            d = int(j * days / n)
            hr = hours[j % len(hours)]
            ts = t0 + timedelta(days=d, hours=hr)
            if hr < 6:  # gece yarısından sonra -> ertesi gün
                ts += timedelta(days=1)
            df.at[i, "timestamp"] = ts.isoformat(timespec="minutes")
            df.at[i, "trap_id"] = s["traps"][0]["id"]
            df.at[i, "simulated"] = True
    return df


def load_inventory() -> pd.DataFrame:
    return pd.read_csv(META / "images.csv", keep_default_na=False)


if __name__ == "__main__":
    build_inventory()
