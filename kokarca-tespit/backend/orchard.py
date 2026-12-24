"""Ağaç tarama, bahçe haritası ve uyarı uçları (backend/app.py içine eklenir)."""
from __future__ import annotations

import base64
import json
import shutil
import sqlite3
import tempfile
from datetime import date as Date, datetime
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from kokarca.config import DATA, OUTPUTS, class_tr

router = APIRouter(prefix="/api")


def Me():
    """Giriş yapan kullanıcının numarası ya da None. hesap.py bu dosyayı kullandığı için geç yüklenir."""
    async def dep(request: Request):
        from .hesap import current
        u = current(request.headers.get("authorization"))
        return u and u["id"]
    return Depends(dep)


DB = DATA / "orchard.sqlite"
MAX_BYTES = 300 * 1024 * 1024
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".avi", ".webm", ".mkv", ".3gp"}
LEVELS = {"yok": 0, "düşük": 1, "orta": 2, "yüksek": 3}


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS orchards (id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, name TEXT,
            rows INTEGER, cols INTEGER, lat REAL, lon REAL);
        CREATE TABLE IF NOT EXISTS scans (id INTEGER PRIMARY KEY AUTOINCREMENT,
            orchard_id INTEGER REFERENCES orchards(id) ON DELETE CASCADE, row INTEGER, col INTEGER, created TEXT,
            halys INTEGER, green INTEGER, other INTEGER, eggs INTEGER DEFAULT 0, source TEXT, note TEXT);
        CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT,
            orchard_id INTEGER REFERENCES orchards(id) ON DELETE CASCADE, date TEXT, kind TEXT, row INTEGER, col INTEGER,
            count INTEGER, note TEXT);
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, salt BLOB, hash BLOB, role TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, expires TEXT);
        CREATE TABLE IF NOT EXISTS marks (owner INTEGER, key TEXT, changed TEXT, gone INTEGER, PRIMARY KEY (owner, key));
        CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE, created TEXT, user_id INTEGER,
            crop TEXT, guess TEXT, conf REAL, note TEXT, answer TEXT, answer_note TEXT, expert_id INTEGER, answered TEXT);""")
    if "owner" not in {c["name"] for c in con.execute("PRAGMA table_info(orchards)")}:  # 1.3 ve öncesinin veritabanı
        con.execute("ALTER TABLE orchards ADD COLUMN owner INTEGER")
    return con


def _jpg(img: np.ndarray, q: int = 82) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1]).decode()


# --------------------------------------------------------------------------- ağaç tarama
@router.get("/tree/info")
def tree_info():
    from kokarca.tree_scan import DEFAULT_CONF, tree_model_path
    p, res = tree_model_path(), OUTPUTS / "tree_results.json"
    return {"model": p.stem if p else None, "default_conf": DEFAULT_CONF,
            "results": json.loads(res.read_text(encoding="utf-8")) if res.exists() else None}


@router.post("/tree/scan")
def tree_scan(files: list[UploadFile] = File(...), conf: float | None = Form(None), classify: bool = Form(False)):
    """Bir video ya da en çok 20 fotoğraf. Videoda aynı böcek bir kez sayılır; fotoğraflar toplanır."""
    from kokarca.tree_scan import DEFAULT_CONF, scan_photos, scan_video
    conf = DEFAULT_CONF if conf is None else conf
    video = [f for f in files if Path(f.filename or "").suffix.lower() in VIDEO_EXT or (f.content_type or "").startswith("video/")]
    if video and len(files) > 1:
        raise HTTPException(400, "Bir seferde tek video ya da yalnızca fotoğraf yükleyin")
    if any((f.size or 0) > MAX_BYTES for f in files):
        raise HTTPException(413, "Dosya çok büyük (en çok 300 MB)")
    try:
        if video:
            suffix = Path(video[0].filename or "v.mp4").suffix or ".mp4"
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
                p = Path(td) / f"tarama{suffix}"
                with p.open("wb") as out:
                    shutil.copyfileobj(video[0].file, out)
                r = scan_video(p, conf=conf, classify=classify)
        else:
            if len(files) > 20:
                raise HTTPException(400, "En çok 20 fotoğraf yükleyin")
            ims = [cv2.imdecode(np.frombuffer(f.file.read(), np.uint8), cv2.IMREAD_COLOR) for f in files]
            if any(i is None for i in ims):
                raise HTTPException(400, "Fotoğraflardan biri okunamadı")
            r = scan_photos(ims, conf=conf, classify=classify)
    except FileNotFoundError as e:
        raise HTTPException(503, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    r["tracks"] = [{"id": k.id, "cls": k.cls, "label_tr": class_tr(k.cls), "conf": round(k.best_conf, 3), "hits": k.hits,
                    "first": round(k.first, 2), "last": round(k.last, 2), "size": round(k.size, 4),
                    "crop": _jpg(k.crop) if k.crop is not None else None} for k in r["tracks"][:200]]
    r["best_frame"] = _jpg(r["best_frame"]) if r["best_frame"] is not None else None
    return r


# --------------------------------------------------------------------------- bahçe haritası
class OrchardIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    rows: int = Field(ge=1, le=60)
    cols: int = Field(ge=1, le=60)
    lat: float | None = Field(None, ge=35, le=43)
    lon: float | None = Field(None, ge=25, le=45)


class ScanIn(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    halys: int = Field(ge=0, le=10000)
    green: int = Field(0, ge=0, le=10000)
    other: int = Field(0, ge=0, le=10000)
    eggs: int = Field(0, ge=0, le=1000)
    source: str = Field("elle", max_length=20)
    note: str = Field("", max_length=300)


def _orchard(con, oid: int, own: int | None) -> dict:
    o = con.execute("SELECT * FROM orchards WHERE id=? AND owner IS ?", (oid, own)).fetchone()
    if o is None:
        raise HTTPException(404, "bahçe bulunamadı")
    o = dict(o)
    del o["owner"]
    return o


@router.get("/orchards")
def orchards(own: int | None = Me()):
    con = _db()
    with con:
        rows = con.execute("""SELECT o.*, COUNT(s.id) AS n_scans, MAX(s.created) AS last_scan FROM orchards o
                              LEFT JOIN scans s ON s.orchard_id=o.id WHERE o.owner IS ? GROUP BY o.id ORDER BY o.id""", (own,)).fetchall()
    con.close()
    return [{k: r[k] for k in r.keys() if k != "owner"} for r in rows]


@router.post("/orchards")
def add_orchard(o: OrchardIn, own: int | None = Me()):
    con = _db()
    with con:
        cur = con.execute("INSERT INTO orchards (created,name,rows,cols,lat,lon,owner) VALUES (?,?,?,?,?,?,?)",
                          (datetime.now().isoformat(timespec="seconds"), o.name.strip(), o.rows, o.cols, o.lat, o.lon, own))
    con.close()
    return {"id": cur.lastrowid}


@router.get("/orchards/{oid}")
def orchard(oid: int, own: int | None = Me()):
    con = _db()
    with con:
        o = _orchard(con, oid, own)
        scans = [dict(r) for r in con.execute("SELECT * FROM scans WHERE orchard_id=? ORDER BY created, id", (oid,))]
    con.close()
    return {"orchard": o, "scans": scans}


@router.post("/orchards/{oid}/scans")
def add_scan(oid: int, s: ScanIn, own: int | None = Me()):
    con = _db()
    with con:
        o = _orchard(con, oid, own)
        if s.row >= o["rows"] or s.col >= o["cols"]:
            raise HTTPException(400, "ağaç bahçe sınırları dışında")
        cur = con.execute("INSERT INTO scans (orchard_id,row,col,created,halys,green,other,eggs,source,note) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (oid, s.row, s.col, datetime.now().isoformat(timespec="seconds"), s.halys, s.green, s.other, s.eggs, s.source, s.note))
    con.close()
    return {"id": cur.lastrowid}


@router.delete("/orchards/{oid}/scans/{sid}")
def del_scan(oid: int, sid: int, own: int | None = Me()):
    con = _db()
    with con:
        o = _orchard(con, oid, own)
        x = con.execute("SELECT * FROM scans WHERE id=? AND orchard_id=?", (sid, oid)).fetchone()
        n = con.execute("DELETE FROM scans WHERE id=? AND orchard_id=?", (sid, oid)).rowcount
        if n:
            mark(con, own, [scan_key(o, x)], True)
    con.close()
    if not n:
        raise HTTPException(404, "kayıt bulunamadı")
    return {"ok": True}


@router.delete("/orchards/{oid}")
def del_orchard(oid: int, own: int | None = Me()):
    """Bahçeyi, taramalarını ve günlüğünü siler (arayüz önce sorar ve geri alma sunar)."""
    con = _db()
    with con:
        o = _orchard(con, oid, own)
        con.execute("DELETE FROM orchards WHERE id=?", (oid,))
        mark(con, own, [orchard_key(o)], True)
    con.close()
    return {"ok": True}


# --------------------------------------------------------------------------- bahçe günlüğü
class EventIn(BaseModel):
    date: Date
    kind: Literal["tuzak", "mücadele", "gözlem"]
    row: int | None = Field(None, ge=0)
    col: int | None = Field(None, ge=0)
    count: int | None = Field(None, ge=0, le=10000)  # yalnızca tuzak kontrolü: son kontrolden beri yeni kokarca
    note: str = Field("", max_length=300)


def _check_event(o: dict, e: EventIn) -> None:
    if (e.row is None) != (e.col is None):
        raise HTTPException(400, "ağaç için sıra ve ağaç numarası birlikte verilmeli")
    if e.row is not None and (e.row >= o["rows"] or e.col >= o["cols"]):
        raise HTTPException(400, "ağaç bahçe sınırları dışında")
    if e.kind == "tuzak" and e.count is None:
        raise HTTPException(400, "tuzak kontrolünde böcek sayısı gerekli")


def _put_event(con, oid: int, e: EventIn) -> int:
    return con.execute("INSERT INTO events (orchard_id,date,kind,row,col,count,note) VALUES (?,?,?,?,?,?,?)",
                       (oid, e.date.isoformat(), e.kind, e.row, e.col, e.count if e.kind == "tuzak" else None, e.note.strip())).lastrowid


@router.get("/orchards/{oid}/events")
def events(oid: int, own: int | None = Me()):
    con = _db()
    with con:
        _orchard(con, oid, own)
        rows = [dict(r) for r in con.execute("SELECT * FROM events WHERE orchard_id=? ORDER BY date, id", (oid,))]
    con.close()
    return rows


@router.post("/orchards/{oid}/events")
def add_event(oid: int, e: EventIn, own: int | None = Me()):
    con = _db()
    with con:
        _check_event(_orchard(con, oid, own), e)
        eid = _put_event(con, oid, e)
    con.close()
    return {"id": eid}


@router.delete("/orchards/{oid}/events/{eid}")
def del_event(oid: int, eid: int, own: int | None = Me()):
    con = _db()
    with con:
        o = _orchard(con, oid, own)
        x = con.execute("SELECT * FROM events WHERE id=? AND orchard_id=?", (eid, oid)).fetchone()
        n = con.execute("DELETE FROM events WHERE id=? AND orchard_id=?", (eid, oid)).rowcount
        if n:
            mark(con, own, [event_key(o, x)], True)
    con.close()
    if not n:
        raise HTTPException(404, "kayıt bulunamadı")
    return {"ok": True}


# --------------------------------------------------------------------------- yedek
class ScanBackup(ScanIn):
    created: datetime


class OrchardBackup(OrchardIn):
    created: datetime
    scans: list[ScanBackup] = Field(default_factory=list, max_length=50000)
    events: list[EventIn] = Field(default_factory=list, max_length=20000)


class Backup(BaseModel):
    app: Literal["kokarca"]
    version: Literal[1]
    created: datetime | None = None
    orchards: list[OrchardBackup] = Field(max_length=500)


SCAN_COLS = ("row", "col", "created", "halys", "green", "other", "eggs", "source", "note")
EVENT_COLS = ("date", "kind", "row", "col", "count", "note")


iso = lambda d: d if isinstance(d, str) else d.replace(tzinfo=None).isoformat(timespec="seconds")


# Eşitlemede silinenler de öbür tarafa geçsin diye her silme ve geri alma, kaydın içeriğinden üretilen anahtarla
# işaretlenir (telefondaki offline/orchard.ts aynı anahtarı üretir). Aynı anahtarda en son işaret geçerlidir.
def orchard_key(o) -> str:
    return f"o|{o['name']}|{o['created']}"


def _txt(v) -> str:
    return "" if v is None else str(v)


def scan_key(o, x) -> str:
    return "|".join(["s", o["name"], o["created"], *(_txt(x[c]) for c in SCAN_COLS)])


def event_key(o, x) -> str:
    return "|".join(["e", o["name"], o["created"], *(_txt(x[c]) for c in EVENT_COLS)])


def merge_marks(con, own: int | None, new: dict[str, tuple[str, bool]]) -> dict[str, tuple[str, bool]]:
    have = {r["key"]: (r["changed"], bool(r["gone"])) for r in con.execute("SELECT * FROM marks WHERE owner=?", (own or 0,))}
    for k, v in new.items():
        if k not in have or v[0] > have[k][0]:
            have[k] = v
            con.execute("INSERT OR REPLACE INTO marks (owner,key,changed,gone) VALUES (?,?,?,?)", (own or 0, k, *v))
    return have


def mark(con, own: int | None, keys: list[str], gone: bool) -> None:
    now = datetime.now().isoformat(timespec="milliseconds")
    if not gone:  # geri yükleme: yalnızca silinmiş görünen anahtarlar canlandırılır
        have = merge_marks(con, own, {})
        keys = [k for k in keys if have.get(k, ("", False))[1]]
    merge_marks(con, own, {k: (now, gone) for k in keys})


def get_backup(con, own: int | None) -> dict:
    out = [{**{k: o[k] for k in ("name", "created", "rows", "cols", "lat", "lon")},
            "scans": [dict(s) for s in con.execute(f"SELECT {','.join(SCAN_COLS)} FROM scans WHERE orchard_id=? ORDER BY created, id", (o["id"],))],
            "events": [dict(e) for e in con.execute(f"SELECT {','.join(EVENT_COLS)} FROM events WHERE orchard_id=? ORDER BY date, id", (o["id"],))]}
           for o in con.execute("SELECT * FROM orchards WHERE owner IS ? ORDER BY id", (own,)).fetchall()]
    return {"app": "kokarca", "version": 1, "created": datetime.now().isoformat(timespec="seconds"), "orchards": out}


def put_backup(con, own: int | None, b: Backup, gone: set[str] = frozenset()) -> tuple[dict, list[str]]:
    """Eksik kayıtları ekler. gone: silinmiş sayılan anahtarlar (eklenmez)."""
    n, keys = {"orchards": 0, "scans": 0, "events": 0}, []
    for o in b.orchards:
        head = {"name": o.name.strip(), "created": iso(o.created)}
        keys.append(orchard_key(head))
        if keys[-1] in gone:
            continue
        for s in o.scans:
            if s.row >= o.rows or s.col >= o.cols:
                raise HTTPException(400, f"{o.name}: ağaç bahçe sınırları dışında")
        hit = con.execute("SELECT id FROM orchards WHERE name=? AND created=? AND owner IS ?", (head["name"], head["created"], own)).fetchone()
        if hit:
            oid = hit["id"]
        else:
            oid = con.execute("INSERT INTO orchards (created,name,rows,cols,lat,lon,owner) VALUES (?,?,?,?,?,?,?)",
                              (head["created"], head["name"], o.rows, o.cols, o.lat, o.lon, own)).lastrowid
            n["orchards"] += 1
        have = {tuple(r) for r in con.execute(f"SELECT {','.join(SCAN_COLS)} FROM scans WHERE orchard_id=?", (oid,))}
        for s in o.scans:
            v = (s.row, s.col, iso(s.created), s.halys, s.green, s.other, s.eggs, s.source, s.note)
            keys.append(scan_key(head, dict(zip(SCAN_COLS, v))))
            if v not in have and keys[-1] not in gone:
                con.execute(f"INSERT INTO scans (orchard_id,{','.join(SCAN_COLS)}) VALUES (?,?,?,?,?,?,?,?,?,?)", (oid, *v))
                have.add(v)
                n["scans"] += 1
        have = {tuple(r) for r in con.execute(f"SELECT {','.join(EVENT_COLS)} FROM events WHERE orchard_id=?", (oid,))}
        for e in o.events:
            _check_event({"rows": o.rows, "cols": o.cols}, e)
            v = (e.date.isoformat(), e.kind, e.row, e.col, e.count if e.kind == "tuzak" else None, e.note.strip())
            keys.append(event_key(head, dict(zip(EVENT_COLS, v))))
            if v not in have and keys[-1] not in gone:
                _put_event(con, oid, e)
                have.add(v)
                n["events"] += 1
    return n, keys


def remove_marked(con, own: int | None, gone: set[str]) -> None:
    if not gone:
        return
    for o in con.execute("SELECT * FROM orchards WHERE owner IS ?", (own,)).fetchall():
        if orchard_key(o) in gone:
            con.execute("DELETE FROM orchards WHERE id=?", (o["id"],))
            continue
        for table, key in (("scans", scan_key), ("events", event_key)):
            for x in con.execute(f"SELECT * FROM {table} WHERE orchard_id=?", (o["id"],)).fetchall():
                if key(o, x) in gone:
                    con.execute(f"DELETE FROM {table} WHERE id=?", (x["id"],))


@router.get("/backup")
def backup(own: int | None = Me()):
    """Bütün bahçeler tek dosyada. Telefon uygulamasının yedeğiyle aynı biçim: biri diğerinde açılabilir."""
    con = _db()
    with con:
        out = get_backup(con, own)
    con.close()
    return out


@router.post("/restore")
def restore(b: Backup, own: int | None = Me()):
    """Yedeği var olan kayıtlara EKLER; hiçbir kaydı silmez. Aynı yedek iki kez yüklenirse kayıtlar çoğalmaz."""
    con = _db()
    try:
        with con:  # hata olursa yarım yükleme kalmaz
            n, keys = put_backup(con, own, b)
            mark(con, own, keys, False)
    finally:
        con.close()
    return n


@router.get("/season")
def season():
    """Yılın her günü için üç yıllık ortalama kuşak ve sıcaklık (gerçek hava verisi; bugünün hava durumu değildir)."""
    p = OUTPUTS / "season_normals.json"
    if not p.exists():
        raise HTTPException(503, "mevsim verisi yok: python -m kokarca.season")
    return json.loads(p.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- uyarılar
@router.get("/alerts")
def alerts(date: str | None = None, own: int | None = Me()):
    """Risk düzeyi son 7 günde yükselen tuzaklar ve son taramada kokarca sayısı artan ağaçlar."""
    out, p = [], OUTPUTS / "risk_daily.csv"
    day = None
    if p.exists():
        df = pd.read_csv(p, parse_dates=["date"])
        df = df[df.year == df.year.max()]
        day = pd.Timestamp(date) if date else df.date.max()
        now, old = df[df.date == day].set_index("trap_id"), df[df.date == day - pd.Timedelta(days=7)].set_index("trap_id")
        for tid, r in now.iterrows():
            before = old.risk_label.get(tid, "düşük")
            if LEVELS[r.risk_label] > LEVELS[before]:
                out.append({"key": f"trap-{tid}-{day.date()}-{r.risk_label}", "kind": "tuzak", "level": r.risk_label,
                            "title": f"{r.trap_name}: risk {before} → {r.risk_label}",
                            "text": f"Son 7 günde {int(round(r.new_7d))} yeni kahverengi kokarca, risk puanı {r.risk:.0f}/100.",
                            "simulated": any(k in str(r.source) for k in ("sentetik", "simüle"))})
    con = _db()
    with con:
        rows = con.execute("""SELECT s.*, o.name FROM scans s JOIN orchards o ON o.id=s.orchard_id
                              WHERE o.owner IS ? ORDER BY s.orchard_id, s.row, s.col, s.created, s.id""", (own,)).fetchall()
    con.close()
    last: dict = {}
    for r in rows:
        last.setdefault((r["orchard_id"], r["row"], r["col"]), []).append(r)
    for (oid, row, col), ss in last.items():
        if len(ss) > 1 and ss[-1]["halys"] > ss[-2]["halys"]:
            a, b = ss[-2]["halys"], ss[-1]["halys"]
            out.append({"key": f"tree-{ss[-1]['id']}", "kind": "ağaç", "level": "orta", "simulated": False,
                        "title": f"{ss[-1]['name']}, sıra {row + 1} ağaç {col + 1}: {a} → {b} kokarca",
                        "text": "Son taramada kahverengi kokarca sayısı bir önceki taramaya göre arttı."})
    out.sort(key=lambda a: -LEVELS[a["level"]])
    return {"date": str(day.date()) if day is not None else None, "alerts": out}
