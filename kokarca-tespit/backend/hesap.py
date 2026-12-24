"""İsteğe bağlı kullanıcı hesabı. Kendi sunucunuzda durur; hesap açmadan kullanım eskisi gibi sürer.

Hesapsız kayıtlar "ortak" sayılır (owner boş). Giriş yapan kişi yalnızca kendi bahçelerini görür.
Uzman yetkisi arayüzden verilemez; sunucunun sahibi verir:
  python -m backend.hesap uzman <kullanıcı adı>
  python -m backend.hesap liste
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sys
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from . import orchard as O

router = APIRouter(prefix="/api/hesap")
DAYS, TRIES, WAIT = 60, 5, 60
_fails: dict[tuple[str, str], list[float]] = {}


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current(authorization: str | None = Header(None)) -> dict | None:
    """Giriş yapan kullanıcı; başlık hiç gönderilmediyse None (hesapsız kullanım)."""
    if not authorization:
        return None
    con = O._db()
    try:
        u = con.execute("""SELECT u.id, u.name, u.role FROM sessions s JOIN users u ON u.id=s.user_id
                           WHERE s.token=? AND s.expires>?""",
                        (_token_hash(authorization.removeprefix("Bearer ").strip()), datetime.now().isoformat())).fetchone()
    finally:
        con.close()
    if u is None:
        raise HTTPException(401, "Oturum süresi doldu, yeniden giriş yapın")
    return dict(u)


def expert(me: dict | None = Depends(current)) -> dict:
    if me is None or me["role"] != "uzman":
        raise HTTPException(403, "Bu sayfa uzman hesabı ister")
    return me


class Login(BaseModel):
    name: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=8, max_length=200)


def _open(con, uid: int) -> str:
    token = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sessions WHERE expires<?", (datetime.now().isoformat(),))
    con.execute("INSERT INTO sessions (token,user_id,expires) VALUES (?,?,?)",
                (_token_hash(token), uid, (datetime.now() + timedelta(days=DAYS)).isoformat()))
    return token


@router.post("/kayit")
def register(b: Login):
    if os.environ.get("KOKARCA_KAYIT") == "0":
        raise HTTPException(403, "Bu sunucuda yeni hesap açma kapalı")
    name = b.name.strip().lower()
    if not re.fullmatch(r"[a-z0-9çğıöşü._-]{3,40}", name):
        raise HTTPException(400, "Kullanıcı adında yalnızca harf, rakam, nokta, tire ve alt çizgi olabilir")
    salt, con = secrets.token_bytes(16), O._db()
    try:
        with con:
            if con.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone():
                raise HTTPException(409, "Bu kullanıcı adı alınmış")
            uid = con.execute("INSERT INTO users (name,salt,hash,role,created) VALUES (?,?,?,'üretici',?)",
                              (name, salt, _hash(b.password, salt), datetime.now().isoformat(timespec="seconds"))).lastrowid
            return {"token": _open(con, uid), "name": name, "role": "üretici"}
    finally:
        con.close()


@router.post("/giris")
def login(b: Login, request: Request):
    name = b.name.strip().lower()
    key, now = (request.client.host if request.client else "", name), time.monotonic()
    recent = [x for x in _fails.get(key, []) if now - x < WAIT]
    if len(recent) >= TRIES:
        raise HTTPException(429, "Çok fazla hatalı deneme. Bir dakika sonra yeniden deneyin")
    con = O._db()
    try:
        with con:
            u = con.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
            # kullanıcı yoksa da aynı hesap yapılır: süre farkından adın kayıtlı olduğu anlaşılmasın
            good = hmac.compare_digest(_hash(b.password, u["salt"] if u else b"0" * 16), u["hash"] if u else b"0" * 64)
            if not u or not good:
                _fails[key] = [*recent, now]
                raise HTTPException(401, "Kullanıcı adı ya da parola yanlış")
            _fails.pop(key, None)
            return {"token": _open(con, u["id"]), "name": u["name"], "role": u["role"]}
    finally:
        con.close()


@router.get("/ben")
def me(u: dict | None = Depends(current)):
    return u and {"name": u["name"], "role": u["role"]}


@router.post("/cikis")
def logout(authorization: str | None = Header(None)):
    con = O._db()
    with con:
        con.execute("DELETE FROM sessions WHERE token=?", (_token_hash((authorization or "").removeprefix("Bearer ").strip()),))
    con.close()
    return {"ok": True}


if __name__ == "__main__":
    con = O._db()
    with con:
        if len(sys.argv) == 3 and sys.argv[1] in ("uzman", "üretici"):
            n = con.execute("UPDATE users SET role=? WHERE name=?", (sys.argv[1], sys.argv[2].lower())).rowcount
            print("Tamam" if n else "Bu adda kullanıcı yok")
        elif sys.argv[1:] == ["liste"]:
            for r in con.execute("SELECT name, role, created FROM users ORDER BY id"):
                print(*r)
        else:
            print(__doc__)
    con.close()
