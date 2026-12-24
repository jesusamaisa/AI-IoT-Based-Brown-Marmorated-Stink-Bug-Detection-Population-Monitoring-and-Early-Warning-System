"""Hesap, eşitleme, uzman görüşü, sabit kamera ve canlı kare uçları. Geçici veritabanı ve klasör kullanır."""
import base64
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from fastapi.testclient import TestClient  # noqa: E402

import backend.app as A  # noqa: E402
import backend.ekstra as E  # noqa: E402
import backend.hesap as H  # noqa: E402
import backend.orchard as O  # noqa: E402

PW = "deneme-parolasi-1"


@pytest.fixture()
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "DB", tmp_path / "orchard.sqlite")
    monkeypatch.setattr(E, "CAMERAS", tmp_path / "cameras")
    monkeypatch.delenv("KOKARCA_KAMERA_ANAHTARI", raising=False)
    H._fails.clear()
    return TestClient(A.app)


def join(c, name):
    return {"Authorization": "Bearer " + c.post("/api/hesap/kayit", json={"name": name, "password": PW}).json()["token"]}


def jpg(im):
    return cv2.imencode(".jpg", im)[1].tobytes()


def noise(seed=0, lo=40, hi=220):
    return np.random.default_rng(seed).integers(lo, hi, (480, 640, 3), np.uint8)


# ---------------------------------------------------------------- hesap
def test_accounts_are_separate(c):
    c.post("/api/orchards", json={"name": "Ortak", "rows": 2, "cols": 2})
    a, b = join(c, "ayse"), join(c, "berk")
    oid = c.post("/api/orchards", json={"name": "A bahçesi", "rows": 2, "cols": 2}, headers=a).json()["id"]
    c.post(f"/api/orchards/{oid}/scans", json={"row": 0, "col": 0, "halys": 1}, headers=a)
    names = lambda h: [o["name"] for o in c.get("/api/orchards", headers=h).json()]
    assert names(a) == ["A bahçesi"] and names(b) == [] and names({}) == ["Ortak"]
    for h in (b, {}):  # başkasının bahçesi okunamaz, yazılamaz, silinemez
        assert c.get(f"/api/orchards/{oid}", headers=h).status_code == 404
        assert c.get(f"/api/orchards/{oid}/events", headers=h).status_code == 404
        assert c.post(f"/api/orchards/{oid}/scans", json={"row": 0, "col": 0, "halys": 1}, headers=h).status_code == 404
        assert c.post(f"/api/orchards/{oid}/events", json={"date": "2026-07-01", "kind": "gözlem"}, headers=h).status_code == 404
        assert c.delete(f"/api/orchards/{oid}/scans/1", headers=h).status_code == 404
        assert c.delete(f"/api/orchards/{oid}/events/1", headers=h).status_code == 404
        assert c.delete(f"/api/orchards/{oid}", headers=h).status_code == 404
        assert "A bahçesi" not in c.get("/api/backup", headers=h).text
    assert "owner" not in c.get(f"/api/orchards/{oid}", headers=a).json()["orchard"]


def test_alerts_do_not_leak(c):
    a = join(c, "ayse")
    oid = c.post("/api/orchards", json={"name": "Gizli", "rows": 2, "cols": 2}, headers=a).json()["id"]
    for n in (1, 4):
        c.post(f"/api/orchards/{oid}/scans", json={"row": 0, "col": 0, "halys": n}, headers=a)
    assert "Gizli" in c.get("/api/alerts", headers=a).text and "Gizli" not in c.get("/api/alerts").text


def test_login_rules(c):
    a = join(c, "ayse")
    assert c.get("/api/hesap/ben", headers=a).json() == {"name": "ayse", "role": "üretici"}
    assert c.post("/api/hesap/kayit", json={"name": "AYSE", "password": PW}).status_code == 409
    assert c.post("/api/hesap/kayit", json={"name": "kisa", "password": "123"}).status_code == 422
    assert c.post("/api/hesap/giris", json={"name": "Ayse", "password": PW}).status_code == 200
    c.post("/api/hesap/cikis", headers=a)
    assert c.get("/api/hesap/ben", headers=a).status_code == 401
    codes = [c.post("/api/hesap/giris", json={"name": "ayse", "password": "yanlis-parola"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    raw = O.DB.read_bytes()
    assert PW.encode() not in raw and a["Authorization"][7:].encode() not in raw  # parola ve oturum anahtarı açık yazılmaz


def test_old_database_is_upgraded(c):
    import sqlite3
    con = sqlite3.connect(O.DB)
    con.executescript("""CREATE TABLE orchards (id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, name TEXT, rows INTEGER, cols INTEGER, lat REAL, lon REAL);
        INSERT INTO orchards (created,name,rows,cols) VALUES ('2026-01-01T10:00:00','Eski',2,2);""")
    con.close()
    assert [o["name"] for o in c.get("/api/orchards").json()] == ["Eski"]


# ---------------------------------------------------------------- eşitleme
def phone(scans=(), events=()):
    return {"app": "kokarca", "version": 1, "orchards": [{"name": "B", "created": "2026-07-01T10:00:00", "rows": 3, "cols": 3,
            "scans": list(scans), "events": list(events)}]}


S1 = {"row": 0, "col": 0, "created": "2026-07-02T10:00:00", "halys": 2, "green": 0, "other": 0, "eggs": 0, "source": "elle", "note": ""}
S2 = {**S1, "col": 1, "halys": 5}
KEY1 = "s|B|2026-07-01T10:00:00|0|0|2026-07-02T10:00:00|2|0|0|0|elle|"


def test_sync_merges_and_repeats_safely(c):
    r = c.post("/api/sync", json={"backup": phone([S1])}).json()
    assert len(r["backup"]["orchards"][0]["scans"]) == 1
    r = c.post("/api/sync", json={"backup": phone([S2])}).json()
    assert [s["halys"] for s in r["backup"]["orchards"][0]["scans"]] == [2, 5]
    again = c.post("/api/sync", json={"backup": r["backup"], "marks": r["marks"]}).json()
    assert again["backup"]["orchards"] == r["backup"]["orchards"]


def test_sync_carries_deletes_both_ways(c):
    c.post("/api/sync", json={"backup": phone([S1, S2])})
    mark = {KEY1: {"when": "2026-07-03T10:00:00.000", "gone": True}}
    r = c.post("/api/sync", json={"backup": phone([S2]), "marks": mark}).json()   # telefonda silindi
    assert [s["halys"] for s in r["backup"]["orchards"][0]["scans"]] == [5]
    r = c.post("/api/sync", json={"backup": phone([S1, S2])}).json()              # eski kopyası olan başka telefon geri getiremez
    assert [s["halys"] for s in r["backup"]["orchards"][0]["scans"]] == [5]
    o = c.get("/api/orchards").json()[0]["id"]                                     # webde silinen de telefona gider
    sid = c.get(f"/api/orchards/{o}").json()["scans"][0]["id"]
    c.delete(f"/api/orchards/{o}/scans/{sid}")
    r = c.post("/api/sync", json={"backup": phone([S2])}).json()
    assert r["backup"]["orchards"][0]["scans"] == [] and sum(m["gone"] for m in r["marks"].values()) == 2


def test_undo_after_sync_wins(c):
    c.post("/api/sync", json={"backup": phone([S1])})
    b = c.get("/api/backup").json()
    c.delete(f"/api/orchards/{c.get('/api/orchards').json()[0]['id']}")
    assert c.post("/api/sync", json={"backup": phone([S1])}).json()["backup"]["orchards"] == []
    c.post("/api/restore", json=b)  # geri al
    r = c.post("/api/sync", json={"backup": {"app": "kokarca", "version": 1, "orchards": []}}).json()
    assert len(r["backup"]["orchards"][0]["scans"]) == 1


def test_sync_respects_accounts(c):
    a = join(c, "ayse")
    c.post("/api/sync", json={"backup": phone([S1])}, headers=a)
    assert c.get("/api/orchards").json() == [] and len(c.get("/api/orchards", headers=a).json()) == 1


# ---------------------------------------------------------------- uzman
def test_expert_flow(c):
    crop = "data:image/jpeg;base64," + base64.b64encode(jpg(noise())).decode()
    code = c.post("/api/uzman/sor", json={"crop": crop, "guess": "diger_bocek", "conf": 0.4}).json()["code"]
    assert c.get(f"/api/uzman/cevap?codes={code}").json() == []
    a = join(c, "uzman1")
    assert c.get("/api/uzman/kuyruk").status_code == 403 and c.get("/api/uzman/kuyruk", headers=a).status_code == 403
    con = O._db()
    with con:
        con.execute("UPDATE users SET role='uzman' WHERE name='uzman1'")
    con.close()
    q = c.get("/api/uzman/kuyruk", headers=a).json()["items"]
    assert c.post(f"/api/uzman/{q[0]['id']}", json={"cls": "halyomorpha_halys", "note": "antende beyaz halka"}).status_code == 403
    assert c.post(f"/api/uzman/{q[0]['id']}", json={"cls": "halyomorpha_halys", "note": "antende beyaz halka"}, headers=a).status_code == 200
    r = c.get(f"/api/uzman/cevap?codes={code},baska").json()
    assert len(r) == 1 and r[0]["cls"] == "halyomorpha_halys" and r[0]["expert"] == "uzman1"
    assert c.get("/api/uzman/kuyruk", headers=a).json()["answered"] == 1
    for bad in ("data:image/svg+xml;base64,AAAA", "data:image/jpeg;base64,AAAA"):
        assert c.post("/api/uzman/sor", json={"crop": bad, "guess": "diger_bocek", "conf": 0.4}).status_code == 400


# ---------------------------------------------------------------- kamera
def test_camera_health(c, monkeypatch):
    send = lambda im, cid="K1", **h: c.post(f"/api/cameras/{cid}/frame", files={"file": ("a.jpg", jpg(im), "image/jpeg")}, **h)
    assert send(noise(1)).json()["status"] == "çalışıyor"
    assert send(noise(1)).json()["status"] == "donmuş"
    assert send(noise(2)).json()["status"] == "çalışıyor"
    assert send(noise(3, 0, 20)).json()["status"] == "karanlık"
    assert send(np.full((480, 640, 3), 120, np.uint8)).json()["status"] == "kapalı"
    k = c.get("/api/cameras").json()[0]
    assert k["id"] == "K1" and len(k["frames"]) == 5
    assert c.get(f"/api/cameras/K1/{k['frames'][0]}.jpg").status_code == 200
    assert send(noise(1), "..").status_code in (400, 404, 405) and send(noise(1), "a b").status_code == 400
    monkeypatch.setenv("KOKARCA_KAMERA_ANAHTARI", "gizli")
    assert send(noise(4)).status_code == 401 and send(noise(4), headers={"X-Kamera": "gizli"}).status_code == 200


def test_silent_camera(c):
    import json
    c.post("/api/cameras/K1/frame", files={"file": ("a.jpg", jpg(noise(1)), "image/jpeg")}, data={"hours": 1})
    p = E.CAMERAS / "K1" / "durum.json"
    p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), "when": "2026-01-01T00:00:00"}), encoding="utf-8")
    assert c.get("/api/cameras").json()[0]["status"] == "sessiz"


# ---------------------------------------------------------------- canlı kare
def test_live_frame_finds_bug(c):
    from kokarca.tree_train import TREE, _truth
    if not (TREE / "manifest.csv").exists():
        pytest.skip("ağaç veri seti kurulmamış")
    t = _truth("test")
    f = [k for k, v in t.items() if v["cls"] == ["halyomorpha_halys"]][:6]
    hit = 0
    for k in f:
        b = c.post("/api/live", files={"file": ("a.jpg", (TREE / "images" / k).read_bytes(), "image/jpeg")}, data={"size": "416"}).json()["boxes"]
        x1, y1, x2, y2 = t[k]["boxes"][0]
        hit += any(q[0] < (x1 + x2) / 2 < q[2] and q[1] < (y1 + y2) / 2 < q[3] for q in b)
    assert hit >= 5
    assert c.post("/api/live", files={"file": ("a.jpg", b"x", "image/jpeg")}).status_code == 400


@pytest.mark.skipif(not (ROOT / "outputs" / "timelapse").exists(), reason="zaman atlamalı kareler üretilmemiş")
def test_timelapse(c):
    r = c.get("/api/timelapse").json()
    assert r["simulated_dates"] and len(r["frames"]) > 20 and c.get("/api/timelapse/0.jpg").status_code == 200
