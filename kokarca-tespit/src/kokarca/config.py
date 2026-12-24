"""Merkezi ayar ve yol yardımcıları."""
from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data"
META = DATA / "meta"
EXTERNAL = DATA / "external"
INTERIM = DATA / "interim"
YOLO = DATA / "yolo"
LABELSTUDIO = DATA / "labelstudio"
RUNS = ROOT / "runs"
OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
MODELS = ROOT / "models"
DOCS = ROOT / "docs"

for _p in (META, EXTERNAL, INTERIM, YOLO, LABELSTUDIO, RUNS, OUTPUTS, FIGURES, MODELS):
    _p.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "8")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

# Windows konsolunda Türkçe karakterler için
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:  # pragma: no cover
    pass


@lru_cache(maxsize=1)
def cfg() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def raw_root() -> Path:
    return (ROOT / cfg()["raw_root"]).resolve()


def classes() -> list[str]:
    return list(cfg()["classes"])


def class_tr(name: str) -> str:
    return cfg()["class_names_tr"].get(name, name)


IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def list_images(folder: Path) -> list[Path]:
    def key(p: Path):
        s = p.stem
        return (0, int(s), "") if s.isdigit() else (1, 0, s)

    return sorted((p for p in folder.iterdir() if p.suffix.lower() in IMG_EXT), key=key)
