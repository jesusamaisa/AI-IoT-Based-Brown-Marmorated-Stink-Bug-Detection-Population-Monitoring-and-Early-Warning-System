"""Canlı kamera karesi, telefonla eşitleme, uzman görüşü ve sabit kamera izleme uçları."""
from __future__ import annotations

import base64
import hmac
import json
import os
import re
import secrets
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from kokarca.config import DATA, MODELS, OUTPUTS

from . import orchard as O
from .hesap import current, expert

router = APIRouter(prefix="/api")
CAMERAS = DATA / "cameras"
CLS = ("halyomorpha_halys", "palomena_prasina", "nezara_viridula", "diger_bocek", "yumurta_kumesi")


def _image(raw: bytes, limit: int) -> np.ndarray:
    if len(raw) > limit:
        raise HTTPException(413, "Görüntü çok büyük")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) if raw else None
    if im is None:
        raise HTTPException(400, "Görüntü okunamadı")
    return im


# --------------------------------------------------------------------------- canlı kamera
@lru_cache(maxsize=3)
def _live(size: int):
    import onnxruntime as ort
    p = MODELS / f"agac_yolo11n_{size}.onnx"
    if not p.exists():
        raise HTTPException(503, "canlı tarama modeli yok: python -m kokarca.live_eval export")
    o = ort.SessionOptions()
    o.intra_op_num_threads = 4
    return ort.InferenceSession(str(p), o, providers=["CPUExecutionProvider"])


@router.post("/live")
def live(file: UploadFile = File(...), size: Literal["320", "416", "640"] = Form("640"), conf: float = Form(0.3, ge=0.05, le=0.95)):
    """Tek kare. Dönen kutular 0–1 aralığındadır: [x1, y1, x2, y2, sınıf, güven]. Kare saklanmaz."""
    im, S = _image(file.file.read(), 4_000_000), int(size)
    h, w = im.shape[:2]
    r = min(S / w, S / h)
    nw, nh = max(1, round(w * r)), max(1, round(h * r))
    px, py = (S - nw) // 2, (S - nh) // 2
    c = np.full((S, S, 3), 114, np.uint8)
    c[py:py + nh, px:px + nw] = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA)
    ss = _live(S)
    o = ss.run(None, {ss.get_inputs()[0].name: (c[:, :, ::-1].transpose(2, 0, 1)[None] / 255).astype(np.float32)})[0][0].T
    s, k = o[:, 4:].max(1), o[:, 4:].argmax(1)
    ok = s >= conf
    o, s, k = o[ok], s[ok], k[ok]
    if not len(o):
        return {"boxes": []}
    keep = cv2.dnn.NMSBoxes([[float(a - x / 2), float(b - y / 2), float(x), float(y)] for a, b, x, y in o[:, :4]], s.tolist(), conf, 0.6)
    lim = lambda v: round(float(min(1, max(0, v))), 4)
    return {"boxes": [[lim((o[i, 0] - o[i, 2] / 2 - px) / nw), lim((o[i, 1] - o[i, 3] / 2 - py) / nh),
                       lim((o[i, 0] + o[i, 2] / 2 - px) / nw), lim((o[i, 1] + o[i, 3] / 2 - py) / nh),
                       int(k[i]), round(float(s[i]), 3)] for i in np.ravel(keep)[:100]]}


# --------------------------------------------------------------------------- telefonla eşitleme
class Mark(BaseModel):
    when: datetime
    gone: bool


class Sync(BaseModel):
    backup: O.Backup
    marks: dict[str, Mark] = Field(default_factory=dict, max_length=50000)


@router.post("/sync")
def sync(b: Sync, me: dict | None = Depends(current)):
    """Telefondaki kayıtlarla sunucudakileri birleştirir ve birleşmiş hâlini döndürür. Silinenler de iki tarafa geçer."""
    own = me and me["id"]
    con = O._db()
    try:
        with con:
            marks = O.merge_marks(con, own, {k: (m.when.replace(tzinfo=None).isoformat(timespec="milliseconds"), m.gone) for k, m in b.marks.items()})
            gone = {k for k, (_, g) in marks.items() if g}
            O.put_backup(con, own, b.backup, gone)
            O.remove_marked(con, own, gone)
            out = O.get_backup(con, own)
    finally:
        con.close()
    return {"backup": out, "marks": {k: {"when": w, "gone": g} for k, (w, g) in marks.items()}}


# --------------------------------------------------------------------------- uzman görüşü
class Question(BaseModel):
    crop: str = Field(max_length=600_000)  # data:image/jpeg;base64,...
    guess: Literal[CLS]
    conf: float = Field(ge=0, le=1)
    note: str = Field("", max_length=300)


class Answer(BaseModel):
    cls: Literal[(*CLS, "anlaşılmıyor")]
    note: str = Field("", max_length=500)


@router.post("/uzman/sor")
def ask_expert(q: Question, me: dict | None = Depends(current)):
    if not q.crop.startswith("data:image/jpeg;base64,"):
        raise HTTPException(400, "Fotoğraf JPEG olmalı")
    try:
        _image(base64.b64decode(q.crop.split(",", 1)[1], validate=True), 450_000)
    except ValueError as e:
        raise HTTPException(400, "Fotoğraf okunamadı") from e
    code, con = secrets.token_urlsafe(12), O._db()
    try:
        with con:
            if con.execute("SELECT COUNT(*) FROM reviews WHERE answer IS NULL").fetchone()[0] >= 500:
                raise HTTPException(429, "Bekleyen soru çok fazla, daha sonra deneyin")
            con.execute("INSERT INTO reviews (code,created,user_id,crop,guess,conf,note) VALUES (?,?,?,?,?,?,?)",
                        (code, datetime.now().isoformat(timespec="seconds"), me and me["id"], q.crop, q.guess, q.conf, q.note.strip()))
    finally:
        con.close()
    return {"code": code}


@router.get("/uzman/cevap")
def answers(codes: str = ""):
    """Soruyu gönderen cihaz, kendisine verilen kodla cevabı alır."""
    want = [c for c in codes.split(",") if c][:100]
    con = O._db()
    rows = con.execute(f"""SELECT r.code, r.answer AS cls, r.answer_note AS note, r.answered, u.name AS expert FROM reviews r
                           LEFT JOIN users u ON u.id=r.expert_id WHERE r.answer IS NOT NULL AND r.code IN ({','.join('?' * len(want))})""", want).fetchall()
    con.close()
    return [dict(r) for r in rows]


@router.get("/uzman/kuyruk")
def queue(me: dict = Depends(expert)):
    con = O._db()
    rows = con.execute("SELECT id, created, crop, guess, conf, note FROM reviews WHERE answer IS NULL ORDER BY id LIMIT 50").fetchall()
    done = con.execute("SELECT COUNT(*), SUM(answer=guess) FROM reviews WHERE answer IS NOT NULL").fetchone()
    con.close()
    return {"items": [dict(r) for r in rows], "answered": done[0], "agreed": done[1] or 0}


@router.post("/uzman/{rid}")
def answer(rid: int, a: Answer, me: dict = Depends(expert)):
    con = O._db()
    with con:
        n = con.execute("UPDATE reviews SET answer=?, answer_note=?, expert_id=?, answered=? WHERE id=? AND answer IS NULL",
                        (a.cls, a.note.strip(), me["id"], datetime.now().isoformat(timespec="seconds"), rid)).rowcount
    con.close()
    if not n:
        raise HTTPException(404, "Soru bulunamadı ya da cevaplanmış")
    return {"ok": True}


# --------------------------------------------------------------------------- sabit kameralar
DARK, FLAT, BLUR, SAME = 30, 12, 8, 0.6  # parlaklık, kontrast, netlik, önceki kareden ortalama fark
KEEP = 400
_ID = re.compile(r"[A-Za-z0-9_-]{1,30}")


def frame_status(im: np.ndarray, prev: np.ndarray | None) -> tuple[str, dict]:
    """Kameranın gönderdiği kareden durum: karanlık, kapalı (lens örtülü ya da kirli), bulanık, donmuş, çalışıyor."""
    k = 640 / max(im.shape[:2])
    g = cv2.cvtColor(cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    m = {"bright": float(g.mean()), "std": float(g.std()), "sharp": float(cv2.Laplacian(g, cv2.CV_64F).var())}
    m["diff"] = float(np.abs(g.astype(np.int16) - prev.astype(np.int16)).mean()) if prev is not None and prev.shape == g.shape else None
    s = "karanlık" if m["bright"] < DARK else "kapalı" if m["std"] < FLAT else "bulanık" if m["sharp"] < BLUR \
        else "donmuş" if m["diff"] is not None and m["diff"] < SAME else "çalışıyor"
    return s, {a: None if b is None else round(b, 2) for a, b in m.items()}


def _folder(cid: str):
    if not _ID.fullmatch(cid):
        raise HTTPException(400, "Kamera adında yalnızca harf, rakam, tire ve alt çizgi olabilir")
    return CAMERAS / cid


@router.post("/cameras/{cid}/frame")
def camera_frame(cid: str, file: UploadFile = File(...), hours: float = Form(24, gt=0, le=720), x_kamera: str | None = Header(None)):
    """Kamera (ya da tools/kamera_gonder.py) düzenli olarak kare yollar. hours: beklenen gönderme aralığı."""
    key = os.environ.get("KOKARCA_KAMERA_ANAHTARI")
    if key and not hmac.compare_digest(key.encode(), (x_kamera or "").encode()):
        raise HTTPException(401, "Kamera anahtarı yanlış")
    d, im = _folder(cid), _image(file.file.read(), 15_000_000)
    if not d.exists() and CAMERAS.exists() and len(list(CAMERAS.iterdir())) >= 100:
        raise HTTPException(400, "En çok 100 kamera eklenebilir")
    d.mkdir(parents=True, exist_ok=True)
    last = d / "son.png"  # kayıpsız: donmuş görüntü anlaşılsın
    prev = cv2.imdecode(np.fromfile(str(last), np.uint8), cv2.IMREAD_GRAYSCALE) if last.exists() else None
    status, m = frame_status(im, prev)
    k = 640 / max(im.shape[:2])
    small = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    cv2.imencode(".png", cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))[1].tofile(str(last))
    now = datetime.now()
    cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tofile(str(d / f"{now:%Y%m%dT%H%M%S%f}.jpg"))
    for old in sorted(d.glob("*.jpg"))[:-KEEP]:
        old.unlink()
    (d / "durum.json").write_text(json.dumps({"when": now.isoformat(timespec="seconds"), "status": status, "hours": hours, **m}, ensure_ascii=False), encoding="utf-8")
    return {"status": status, **m}


@router.get("/cameras")
def cameras():
    out = []
    for d in sorted(CAMERAS.iterdir()) if CAMERAS.exists() else []:
        if (d / "durum.json").exists():
            s = json.loads((d / "durum.json").read_text(encoding="utf-8"))
            if datetime.now() - datetime.fromisoformat(s["when"]) > timedelta(hours=1.5 * s["hours"]):
                s["status"] = "sessiz"
            out.append({"id": d.name, **s, "frames": [f.stem for f in sorted(d.glob("*.jpg"))]})
    return out


@router.get("/cameras/{cid}/{stem}.jpg")
def camera_image(cid: str, stem: str):
    p = _folder(cid) / f"{stem}.jpg"
    if not re.fullmatch(r"\d{8}T\d{12}", stem) or not p.exists():
        raise HTTPException(404, "kare bulunamadı")
    return FileResponse(p)


@router.get("/timelapse")
def timelapse():
    p = OUTPUTS / "timelapse" / "liste.json"
    if not p.exists():
        raise HTTPException(503, "zaman atlamalı görüntü yok: python -m kokarca.timelapse")
    return json.loads(p.read_text(encoding="utf-8"))


@router.get("/timelapse/{n}.jpg")
def timelapse_image(n: int):
    p = OUTPUTS / "timelapse" / f"{n:03d}.jpg"
    if not p.exists():
        raise HTTPException(404, "kare bulunamadı")
    return FileResponse(p)
