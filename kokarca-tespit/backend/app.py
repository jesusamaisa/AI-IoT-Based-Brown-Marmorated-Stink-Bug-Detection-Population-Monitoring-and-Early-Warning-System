"""Kokarca Dedektörü – FastAPI arka ucu.

Çalıştırma (proje kökünden):
    python -m uvicorn backend.app:app --port 8000
Ön yüz derlenmişse (frontend/dist) aynı adresten servis edilir: http://localhost:8000
"""
from __future__ import annotations

import base64
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
if str(ROOT) not in sys.path:  # app.py doğrudan çalıştırılınca "backend" paketi bulunsun
    sys.path.insert(0, str(ROOT))

from kokarca.config import EXTERNAL, FIGURES, META, MODELS, OUTPUTS, cfg, class_tr, classes  # noqa: E402
from kokarca.dataset import IMAGES, load_inventory  # noqa: E402

app = FastAPI(title="Kokarca Dedektörü API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                                                 # mobil uygulama (Capacitor WebView) ve mobil önizleme
                                                 "http://localhost", "https://localhost", "capacitor://localhost",
                                                 "http://localhost:5174"],
                   allow_methods=["*"], allow_headers=["*"])

DB = ROOT / "data" / "reports.sqlite"
DB.parent.mkdir(exist_ok=True)
INVENTORY = META / "images.csv"
# Veri seti depoda yoktur; yokken Android uygulamasının küçültülmüş örnekleri kullanılır.
ORNEK = ROOT.parent / "mobil" / "public" / "offline"


def _ornek(name: str):
    p = ORNEK / name
    if not p.exists():
        raise HTTPException(503, "veri seti yok: python -m kokarca.dataset")
    return json.loads(p.read_text(encoding="utf-8"))


def _gorsel(image_id: str) -> Path:
    name = f"{Path(image_id).name}.jpg"
    return IMAGES / name if (IMAGES / name).exists() else ORNEK / "samples" / name


def _db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT,
                   lat REAL, lon REAL, species TEXT, count INTEGER, note TEXT, source TEXT)""")
    return con


def _b64(img: np.ndarray, q: int = 85, max_w: int = 1600) -> str:
    if img.shape[1] > max_w:
        img = cv2.resize(img, (max_w, int(img.shape[0] * max_w / img.shape[1])))
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
    return "data:image/jpeg;base64," + base64.b64encode(buf).decode()


def _read_json(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


# --------------------------------------------------------------------------- genel
@app.get("/api/health")
def health():
    from kokarca.infer import DEFAULT_CLS, DEFAULT_DET, _find
    d, c = _find(DEFAULT_DET), _find(DEFAULT_CLS)
    info = _read_json(d.with_suffix(".json")) if d else None
    return {"ok": True, "detector": d.stem if d else None, "classifier": c.stem if c else None,
            "default_conf": (info or {}).get("conf", 0.25)}


@app.get("/api/meta")
def meta():
    return {"classes": [{"id": c, "tr": class_tr(c)} for c in classes()],
            "traps": cfg()["simulation"]["traps"], "alert": cfg()["alert"],
            "models": sorted(p.stem for p in MODELS.glob("*.pt"))}


# --------------------------------------------------------------------------- tespit
@app.post("/api/detect")
async def detect(file: UploadFile | None = File(None), sample_id: str | None = Form(None),
                 conf: float | None = Form(None, ge=0.01, le=0.99), sahi: bool = Form(False), classify: bool = Form(True),
                 cam: bool = Form(False)):
    from kokarca.infer import draw, engine, summarize
    if file is not None:
        data = np.frombuffer(await file.read(), np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    elif sample_id:
        p = _gorsel(sample_id)
        if not p.exists():
            raise HTTPException(404, "örnek bulunamadı")
        img = cv2.imread(str(p))
    else:
        raise HTTPException(400, "görsel ya da sample_id gerekli")
    if img is None:
        raise HTTPException(400, "görsel okunamadı")
    try:
        eng = engine()
    except FileNotFoundError as e:
        raise HTTPException(503, str(e)) from e
    dets, info = eng.detect(img, conf=conf, sahi=sahi, classify=classify)
    out = {"detections": [d.as_dict() for d in dets], "summary": summarize(dets), "info": info,
           "width": img.shape[1], "height": img.shape[0], "image": _b64(draw(img, dets))}
    if cam:
        from kokarca.analysis import eigencam
        out["cam"] = _b64(eigencam(img, eng.det_path))
    return out


@app.get("/api/samples")
def samples(n: int = 12):
    if not INVENTORY.exists():
        return [{**s, "url": f"/api/image/{s['id']}?w=320"} for s in _ornek("samples.json")][:n]
    inv = load_inventory()
    split = pd.read_csv(ROOT / "data" / "meta" / "split.csv") if (ROOT / "data" / "meta" / "split.csv").exists() else None
    if split is not None:
        inv = inv.merge(split[["image_id", "split"]], on="image_id")
        inv = inv[inv.split == "test"]
    pick = pd.concat([inv[(inv.kind == "trap") & (inv.condition == c)].iloc[::7].head(n // 3) for c in ("day", "night")]
                     + [inv[inv.kind.isin(["closeup", "web"])].head(n // 3)])
    return [{"id": r.image_id, "kind": r.kind, "condition": r.condition, "url": f"/api/image/{r.image_id}?w=320"}
            for r in pick.itertuples()]


@app.get("/api/image/{image_id}")
def image(image_id: str, w: int = 0):
    p = _gorsel(image_id)
    if not p.exists():
        raise HTTPException(404)
    if not w:
        return FileResponse(p)
    img = cv2.imread(str(p))
    img = cv2.resize(img, (w, int(img.shape[0] * w / img.shape[1])), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    from fastapi.responses import Response
    return Response(buf.tobytes(), media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})


# --------------------------------------------------------------------------- tuzak / risk
def _risk_df() -> pd.DataFrame:
    p = OUTPUTS / "risk_daily.csv"
    if not p.exists():
        raise HTTPException(503, "risk verisi yok: python -m kokarca.risk")
    df = pd.read_csv(p, parse_dates=["date"])
    return df[df.year == df.year.max()]


@app.get("/api/traps")
def traps(date: str | None = None):
    df = _risk_df()
    d = pd.Timestamp(date) if date else df.date.max()
    day = df[df.date == d]
    return {"date": str(d.date()), "dates": [str(x.date()) for x in sorted(df.date.unique())],
            "traps": json.loads(day[["trap_id", "trap_name", "region", "lat", "lon", "elevation", "new_halys", "new_7d", "cum_dd",
                                     "generation", "tmean_7d", "risk", "risk_label", "source"]].to_json(orient="records"))}


@app.get("/api/traps/{trap_id}/series")
def trap_series(trap_id: str):
    df = _risk_df()
    s = df[df.trap_id == trap_id]
    if s.empty:
        raise HTTPException(404)
    cols = ["date", "new_halys", "new_7d", "cum_dd", "generation", "temperature_2m_mean", "relative_humidity_2m_mean",
            "precipitation_sum", "risk", "risk_label", "source"]
    s = s[cols].copy()
    s["date"] = s.date.dt.strftime("%Y-%m-%d")
    frames = []
    tc = ROOT / "data" / "interim" / "trap_counts.csv"
    if trap_id == "ORD-01" and tc.exists():
        f = pd.read_csv(tc)
        frames = f.tail(400).to_dict(orient="records")
    return {"trap_id": trap_id, "series": json.loads(s.to_json(orient="records")), "frames": frames}


@app.get("/api/gbif")
def gbif(species: str | None = None):
    if not (EXTERNAL / "gbif_occurrences.csv").exists():
        return [r for r in _ornek("gbif.json") if species in (None, r["species"])]
    g = pd.read_csv(EXTERNAL / "gbif_occurrences.csv").dropna(subset=["lat", "lon"])
    if species:
        g = g[g.species == species]
    return json.loads(g[["species", "country", "lat", "lon", "date", "locality"]].to_json(orient="records"))


@app.get("/api/region")
def region():
    """Batı Karadeniz (Düzce–Sakarya) bölge panosu verisi."""
    ph = OUTPUTS / "region_phenology.csv"
    if not ph.exists():
        raise HTTPException(503, "bölge analizi yok: python -m kokarca.region")
    ro = EXTERNAL / "region_observations.csv"
    obs = pd.read_csv(ro).dropna(subset=["lat", "lon"]) if ro.exists() else pd.DataFrame()
    df = pd.read_csv(OUTPUTS / "risk_daily.csv", parse_dates=["date"])
    df = df[df.year == df.year.max()]
    keep = ["DUZ-01", "SAK-01", "ORD-01"]
    dd = df[df.trap_id.isin(keep)].pivot_table(index="date", columns="trap_id", values="cum_dd").reset_index()
    dd["date"] = dd.date.dt.strftime("%Y-%m-%d")
    west = df[df.region == "Batı Karadeniz"]
    weekly = (west.assign(week=west.date.dt.to_period("W").dt.start_time)
              .groupby(["week", "trap_id"]).new_halys.sum().unstack(fill_value=0).reset_index())
    weekly["week"] = weekly.week.dt.strftime("%Y-%m-%d")
    yearly = pd.read_csv(OUTPUTS / "risk_daily.csv").groupby(["region", "year"]).new_halys.sum().unstack(0)
    with _db() as con:
        rep = con.execute("SELECT COUNT(*) FROM reports WHERE lat BETWEEN 40.5 AND 41.2 AND lon BETWEEN 30.9 AND 31.6").fetchone()[0]
    return {
        "summary": _read_json(OUTPUTS / "region_summary.json"),
        "phenology": pd.read_csv(ph).replace({np.nan: None}).to_dict(orient="records"),
        "observations": json.loads(obs.to_json(orient="records")) if len(obs) else [],
        "dd_2025": json.loads(dd.to_json(orient="records")),
        "weekly_west": json.loads(weekly.to_json(orient="records")),
        "yearly_by_region": {str(k): {r: (None if pd.isna(v) else float(v)) for r, v in row.items()}
                              for k, row in yearly.iterrows()},
        "duzce_reports": int(rep),
    }


@app.get("/api/fuzzy")
def fuzzy(new7: float, generation: float, tmean7: float):
    from kokarca.risk import fuzzy_risk, risk_label
    r = fuzzy_risk(new7, generation, tmean7)
    return {"risk": r, "label": risk_label(r)}


# --------------------------------------------------------------------------- asistan
class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    context: str | None = None


@app.post("/api/ask")
def ask(q: Ask):
    from kokarca.rag import answer
    return answer(q.question, q.context)


# --------------------------------------------------------------------------- bildirim
class Report(BaseModel):
    lat: float = Field(ge=35, le=43)
    lon: float = Field(ge=25, le=45)
    species: str = "halyomorpha_halys"
    count: int = Field(1, ge=0, le=10000)
    note: str = Field("", max_length=500)


@app.post("/api/reports")
def add_report(r: Report):
    with _db() as con:
        con.execute("INSERT INTO reports (created, lat, lon, species, count, note, source) VALUES (?,?,?,?,?,?,?)",
                    (datetime.now().isoformat(timespec="seconds"), r.lat, r.lon, r.species, r.count, r.note, "web"))
    return {"ok": True}


@app.get("/api/reports")
def list_reports():
    with _db() as con:
        rows = con.execute("SELECT id, created, lat, lon, species, count, note FROM reports ORDER BY id DESC LIMIT 500").fetchall()
    return [dict(zip(["id", "created", "lat", "lon", "species", "count", "note"], r)) for r in rows]


# --------------------------------------------------------------------------- sonuçlar
@app.get("/api/results")
def results():
    det = OUTPUTS / "detection_results.csv"
    edge = OUTPUTS / "edge_benchmark.csv"
    return {
        "detection": pd.read_csv(det).replace({np.nan: None}).to_dict(orient="records") if det.exists() else [],
        "classifier": _read_json(OUTPUTS / "classifier_results.json"),
        "forecast": _read_json(OUTPUTS / "forecast_results.json"),
        "sahi": _read_json(OUTPUTS / "sahi_results.json"),
        "baseline": _read_json(OUTPUTS / "baseline_results.json"),
        "tree": _read_json(OUTPUTS / "tree_results.json"),
        "review": _read_json(OUTPUTS / "review_results.json"),
        "retrain": _read_json(OUTPUTS / "trap_compare.json"),
        "edge": pd.read_csv(edge).replace({np.nan: None}).to_dict(orient="records") if edge.exists() else [],
        "dataset": _read_json(OUTPUTS / "dataset_stats.json"),
        "rag": _read_json(OUTPUTS / "rag_eval.json"),
        "best_model": (OUTPUTS / "best_model.txt").read_text().strip() if (OUTPUTS / "best_model.txt").exists() else None,
        "figures": sorted(p.name for p in FIGURES.glob("*") if p.suffix in (".png", ".jpg")),
    }


@app.get("/api/figures/{name}")
def figure(name: str):
    p = FIGURES / Path(name).name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)


@app.get("/api/map", response_class=HTMLResponse)
def folium_map():
    p = OUTPUTS / "risk_map.html"
    if not p.exists():
        raise HTTPException(404)
    return HTMLResponse(p.read_text(encoding="utf-8"))


@app.get("/api/labeling")
def labeling():
    if not INVENTORY.exists():
        return _ornek("labeling.json")
    from kokarca.labelstudio import MANUAL
    inv = load_inventory()
    done = {p.stem for p in MANUAL.glob("*.txt")}
    g = inv.assign(manual=inv.image_id.isin(done)).groupby("kind").manual.agg(["sum", "count"])
    return {"manual": len(done), "total": len(inv), "by_kind": {k: {"done": int(r["sum"]), "total": int(r["count"])}
                                                              for k, r in g.iterrows()}}


# --------------------------------------------------------------------------- ağaç tarama, bahçe, uyarı
from backend.orchard import router as orchard_router  # noqa: E402

from backend.ekstra import router as extra_router  # noqa: E402
from backend.hesap import router as account_router  # noqa: E402

app.include_router(orchard_router)
app.include_router(account_router)
app.include_router(extra_router)


# --------------------------------------------------------------------------- ön yüz
DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        # "../" ile dist dışına çıkılmasın: aksi halde .env gibi dosyalar okunabilirdi
        f = (DIST / full_path).resolve()
        if full_path and f.is_relative_to(DIST.resolve()) and f.is_file():
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
else:
    @app.get("/")
    def root():
        return JSONResponse({"mesaj": "Ön yüz derlenmemiş. frontend klasöründe: npm install && npm run build"})


if __name__ == "__main__":  # VS Code'da ▷ ile çalıştırınca sunucuyu başlat
    import uvicorn

    print("Kokarca Dedektörü: http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
