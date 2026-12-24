"""Uygulama simgesi ve açılış ekranını public/favicon.svg logosundan üretir (Android kaynakları).

  python tools/make_icons.py        (mobil klasöründen; `npx cap add android` sonrasında)
Var olan her splash.png aynı boyutta yeniden çizilir; simgeler tüm yoğunluklar için yazılır.
"""
from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF: SVG -> PNG
from PIL import Image, ImageDraw, ImageFont

MOBIL = Path(__file__).resolve().parents[1]
RES = MOBIL / "android" / "app" / "src" / "main" / "res"
SVG = (MOBIL / "public" / "favicon.svg").read_bytes()
BG = (43, 33, 24)        # #2b2118 (kenar çubuğu rengi)
CREAM = (239, 230, 218)  # #efe6da


def logo(px: int) -> Image.Image:
    doc = fitz.open(stream=SVG, filetype="svg")
    page = doc[0]
    z = px / max(page.rect.width, page.rect.height)
    pm = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=True)
    return Image.frombytes("RGBA", (pm.width, pm.height), pm.samples)


def paste_center(canvas: Image.Image, im: Image.Image, dy: int = 0) -> None:
    canvas.alpha_composite(im, ((canvas.width - im.width) // 2, (canvas.height - im.height) // 2 + dy))


def font(size: int) -> ImageFont.FreeTypeFont:
    for f in ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def main() -> None:
    dens = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
    for d, s in dens.items():
        out = RES / f"mipmap-{d}"
        out.mkdir(exist_ok=True)
        # klasik simge (48 dp): koyu daire/kare zemin + logo
        n = round(48 * s)
        for name, round_ in (("ic_launcher.png", False), ("ic_launcher_round.png", True)):
            im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
            dr = ImageDraw.Draw(im)
            if round_:
                dr.ellipse((0, 0, n - 1, n - 1), fill=BG + (255,))
            else:
                dr.rounded_rectangle((0, 0, n - 1, n - 1), radius=round(n * 0.18), fill=BG + (255,))
            paste_center(im, logo(round(n * 0.66)))
            im.save(out / name)
        # uyarlanabilir simge ön katmanı (108 dp; güvenli alan ortadaki 66 dp)
        n = round(108 * s)
        fg = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        paste_center(fg, logo(round(n * 0.46)))
        fg.save(out / "ic_launcher_foreground.png")
    (RES / "values" / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#2B2118</color>\n</resources>\n',
        encoding="utf-8")

    # açılış ekranları: mevcut her splash.png'yi aynı boyutta yeniden çiz
    for p in RES.glob("drawable*/splash.png"):
        w, h = Image.open(p).size
        im = Image.new("RGBA", (w, h), BG + (255,))
        m = min(w, h)
        lg = logo(round(m * 0.28))
        paste_center(im, lg, dy=-round(m * 0.06))
        dr = ImageDraw.Draw(im)
        f1, f2 = font(round(m * 0.065)), font(round(m * 0.032))
        y = h // 2 - round(m * 0.06) + lg.height // 2 + round(m * 0.05)
        for text, f, col in (("Kokarca Dedektörü", f1, CREAM), ("Fındık bahçesi izleme sistemi", f2, (185, 168, 145))):
            tw = dr.textlength(text, font=f)
            dr.text(((w - tw) / 2, y), text, font=f, fill=col)
            y += round(f.size * 1.35)
        im.convert("RGB").save(p, optimize=True)
        print("splash", p.parent.name, w, h)
    print("simgeler yazıldı")


if __name__ == "__main__":
    main()
