"""Sunucu uçlarının testi. Geçici veritabanı kullanır; gerçek bahçe ve bildirim kayıtlarına dokunmaz.

Çalıştırma: python -m pytest tests/test_api.py -q
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from fastapi.testclient import TestClient  # noqa: E402

import backend.app as A  # noqa: E402
import backend.orchard as O  # noqa: E402


@pytest.fixture()
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "DB", tmp_path / "orchard.sqlite")
    monkeypatch.setattr(A, "DB", tmp_path / "reports.sqlite")
    return TestClient(A.app)


@pytest.mark.parametrize("url", ["/api/health", "/api/meta", "/api/samples", "/api/traps", "/api/gbif", "/api/region", "/api/results",
                                 "/api/labeling", "/api/reports", "/api/tree/info", "/api/orchards", "/api/alerts", "/api/backup", "/api/season"])
def test_get_endpoints(c, url):
    assert c.get(url).status_code == 200


def test_detect_uses_validated_threshold(c):
    """Eşik gönderilmezse modelin doğrulamada seçilen eşiği kullanılır; gönderilen eşik geçerlidir."""
    h = c.get("/api/health").json()
    assert h["detector"] == "tuzak2_yolo11s" and h["default_conf"] == 0.2
    sid = next(s["id"] for s in c.get("/api/samples").json() if s["kind"] == "trap")
    n = {k: len(c.post("/api/detect", data={"sample_id": sid, "classify": "false", **d}).json()["detections"])
         for k, d in {"yok": {}, "aynı": {"conf": "0.2"}, "yüksek": {"conf": "0.8"}}.items()}
    assert n["yok"] == n["aynı"] > n["yüksek"]


def test_reports_roundtrip(c):
    assert c.post("/api/reports", json={"lat": 40.84, "lon": 31.16, "count": 3, "note": "test"}).status_code == 200
    assert c.get("/api/reports").json()[0]["count"] == 3
    assert c.post("/api/reports", json={"lat": 10, "lon": 31}).status_code == 422  # Türkiye dışı


def test_orchard_flow(c):
    oid = c.post("/api/orchards", json={"name": "Test", "rows": 3, "cols": 4}).json()["id"]
    tree = lambda n: c.post(f"/api/orchards/{oid}/scans", json={"row": 1, "col": 2, "halys": n})
    first = tree(1).json()["id"]
    assert not [a for a in c.get("/api/alerts").json()["alerts"] if a["kind"] == "ağaç"]  # tek kayıt uyarı üretmez
    tree(5)
    up = [a for a in c.get("/api/alerts").json()["alerts"] if a["kind"] == "ağaç"]
    assert len(up) == 1 and "1 → 5" in up[0]["title"]
    tree(2)  # azalınca uyarı kalkar
    assert not [a for a in c.get("/api/alerts").json()["alerts"] if a["kind"] == "ağaç"]
    assert len(c.get(f"/api/orchards/{oid}").json()["scans"]) == 3
    assert c.delete(f"/api/orchards/{oid}/scans/{first}").status_code == 200
    assert c.delete(f"/api/orchards/{oid}/scans/{first}").status_code == 404


def test_orchard_limits(c):
    oid = c.post("/api/orchards", json={"name": "Test", "rows": 3, "cols": 4}).json()["id"]
    assert c.post(f"/api/orchards/{oid}/scans", json={"row": 3, "col": 0, "halys": 1}).status_code == 400
    assert c.post(f"/api/orchards/{oid}/scans", json={"row": 0, "col": 0, "halys": -1}).status_code == 422
    assert c.post("/api/orchards", json={"name": "", "rows": 3, "cols": 4}).status_code == 422
    assert c.get("/api/orchards/999").status_code == 404


def test_journal(c):
    oid = c.post("/api/orchards", json={"name": "Test", "rows": 3, "cols": 4}).json()["id"]
    add = lambda **k: c.post(f"/api/orchards/{oid}/events", json={"date": "2026-07-01", "kind": "tuzak", "count": 5, **k})
    assert add().status_code == 200
    eid = add(kind="mücadele", count=None, row=1, col=2, note=" tuzak yenilendi ").json()["id"]
    assert add(count=None).status_code == 400          # tuzak kontrolü sayısız olmaz
    assert add(row=1).status_code == 400               # yarım ağaç adresi
    assert add(row=9, col=0).status_code == 400
    assert add(kind="ilaç").status_code == 422
    assert add(date="dün").status_code == 422
    ev = c.get(f"/api/orchards/{oid}/events").json()
    assert [e["kind"] for e in ev] == ["tuzak", "mücadele"] and ev[1]["note"] == "tuzak yenilendi"
    assert c.delete(f"/api/orchards/{oid}/events/{eid}").status_code == 200
    assert c.delete(f"/api/orchards/{oid}/events/{eid}").status_code == 404


def test_backup_restore_roundtrip(c):
    oid = c.post("/api/orchards", json={"name": "Yedek", "rows": 3, "cols": 4}).json()["id"]
    for n in (2, 5):
        c.post(f"/api/orchards/{oid}/scans", json={"row": 1, "col": 2, "halys": n, "note": "=1+1"})
    c.post(f"/api/orchards/{oid}/events", json={"date": "2026-07-01", "kind": "tuzak", "count": 5})
    b = c.get("/api/backup").json()
    assert c.post("/api/restore", json=b).json() == {"orchards": 0, "scans": 0, "events": 0}   # ikinci kez yüklemek çoğaltmaz
    assert c.delete(f"/api/orchards/{oid}").status_code == 200
    assert c.get("/api/orchards").json() == [] and c.delete(f"/api/orchards/{oid}").status_code == 404
    assert c.post("/api/restore", json=b).json() == {"orchards": 1, "scans": 2, "events": 1}
    again = c.get("/api/backup").json()
    assert again["orchards"] == b["orchards"]


def test_restore_rejects_bad_backup_without_partial_write(c):
    good = {"name": "A", "created": "2026-07-01T10:00:00", "rows": 2, "cols": 2, "scans": [], "events": []}
    bad = {**good, "name": "B", "scans": [{"row": 5, "col": 0, "halys": 1, "created": "2026-07-01T10:00:00"}]}
    assert c.post("/api/restore", json={"app": "kokarca", "version": 1, "orchards": [good, bad]}).status_code == 400
    assert c.get("/api/orchards").json() == []
    assert c.post("/api/restore", json={"app": "baska", "version": 1, "orchards": []}).status_code == 422
    assert c.post("/api/restore", json={"app": "kokarca", "version": 1, "orchards": [{**good, "scans": [{"row": 0, "col": 0, "halys": 1, "created": "x"}]}]}).status_code == 422


def test_season_covers_year(c):
    s = c.get("/api/season").json()
    assert len(s["places"]) == 11 and all(len(p["gen"]) == len(p["t7"]) == 365 for p in s["places"])
    assert all(a <= b + 1e-9 for p in s["places"] for a, b in zip(p["gen"], p["gen"][1:]))   # kuşak yıl içinde azalmaz


def test_trap_alerts_have_unique_keys(c):
    for d in ("2025-07-15", "2025-08-15", "2025-09-15"):
        a = c.get(f"/api/alerts?date={d}").json()["alerts"]
        assert len({x["key"] for x in a}) == len(a)


def test_scan_rejects_bad_files(c):
    r = c.post("/api/tree/scan", files=[("files", ("a.jpg", b"bozuk", "image/jpeg"))])
    assert r.status_code == 400
    r = c.post("/api/tree/scan", files=[("files", ("a.mp4", b"x", "video/mp4")), ("files", ("b.mp4", b"x", "video/mp4"))])
    assert r.status_code == 400


@pytest.mark.parametrize("path", ["/..%2f..%2fconfig.yaml", "/..%2F..%2Frequirements.txt", "/%2e%2e%2f%2e%2e%2fconfig.yaml", "/..%5c..%5cconfig.yaml",
                                  "/api/figures/..%2f..%2fconfig.yaml"])
def test_no_path_traversal(c, path):
    """Ön yüz sunucusu dist dışındaki dosyaları (ör. .env) vermemeli."""
    r = c.get(path)
    assert r.status_code == 404 or "<!doctype html>" in r.text[:200].lower(), r.text[:80]


def test_no_key_in_responses(c):
    for u in ("/api/health", "/api/meta"):
        assert "sk-ant" not in c.get(u).text
