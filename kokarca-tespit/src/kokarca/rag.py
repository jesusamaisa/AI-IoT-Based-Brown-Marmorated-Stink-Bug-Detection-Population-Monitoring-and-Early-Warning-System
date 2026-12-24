"""RAG tabanlı mücadele asistanı (Proje 8).

1) docs/bilgi_tabani/*.md başlıklara göre parçalanır (chunk).
2) Karakter n-gram TF-IDF ile vektörleştirilir (Türkçe ekler için kelime yerine
   karakter n-gram daha dayanıklıdır; ek bir model indirmeden çevrimdışı çalışır).
3) Soru için en benzer parçalar bulunur.
4) Claude kimlik bilgisi varsa (ANTHROPIC_API_KEY ya da `ant auth login`) cevap yalnızca bu
   parçalara dayanarak, kaynak göstererek üretilir; yoksa en ilgili parçalar özetsiz döner.
   Tespit sonucu (ör. "tuzakta 18 H. halys") bağlam olarak eklenebilir.

  python -m kokarca.rag "Samuray arısı ne işe yarar?"
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import DOCS

KB = DOCS / "bilgi_tabani"
MODEL = os.environ.get("KOKARCA_LLM_MODEL", "claude-opus-5-5")

SYSTEM = (
    "Sen fındık üreticilerine kokarca (özellikle kahverengi kokarca, Halyomorpha halys) konusunda yardım eden "
    "bir tarım asistanısın. Yalnızca verilen KAYNAK parçalarındaki bilgilere dayanarak, sade Türkçe ile kısa ve "
    "uygulanabilir cevap ver. Her bilgiyi hangi kaynaktan aldığını köşeli parantezle belirt, ör. [2]. Kaynaklarda "
    "olmayan bir şey sorulursa bunu açıkça söyle ve il/ilçe tarım müdürlüğüne yönlendir. İlaç adı, doz veya kesin "
    "ilaçlama tarihi uydurma; kimyasal mücadele için her zaman resmi öneriye yönlendir."
)


@dataclass
class Chunk:
    doc: str
    title: str
    heading: str
    text: str
    source: str


def load_chunks() -> list[Chunk]:
    chunks = []
    for p in sorted(KB.glob("*.md")):
        raw = p.read_text(encoding="utf-8")
        meta = {}
        m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
        if m:
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            raw = raw[m.end():]
        for sec in re.split(r"\n(?=# )", raw):
            sec = sec.strip()
            if not sec:
                continue
            lines = sec.splitlines()
            heading = lines[0].lstrip("# ").strip()
            body = "\n".join(lines[1:]).strip()
            chunks.append(Chunk(p.stem, meta.get("baslik", p.stem), heading, body, meta.get("kaynak", "")))
    return chunks


_TR = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")
STOP = {"ve", "ile", "bir", "bu", "ne", "mi", "mı", "mu", "mü", "için", "nasıl", "nedir", "da", "de", "ki",
        "ya", "veya", "çok", "en", "olan", "gibi", "kaç", "zaman", "yapmalıyım", "yapayım"}


def _stem_tokens(text: str) -> str:
    """Basit Türkçe kök yaklaşımı: küçük harf + ilk 5 harf (ekleri kırpar)."""
    toks = re.findall(r"[a-zçğıöşü]+", text.translate(_TR).lower())
    return " ".join(t[:5] for t in toks if t not in STOP and len(t) > 1)


@lru_cache(maxsize=1)
def index():
    from sklearn.feature_extraction.text import TfidfVectorizer
    chunks = load_chunks()
    docs = [f"{c.heading}. {c.heading}. {c.text}" for c in chunks]
    vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True, sublinear_tf=True)
    vw = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\S+")
    Xc = vc.fit_transform(docs)
    Xw = vw.fit_transform([_stem_tokens(d) for d in docs])
    return chunks, (vc, vw), (Xc, Xw)


def retrieve(q: str, k: int = 4) -> list[tuple[Chunk, float]]:
    """Hibrit skor: karakter n-gram (yazım hatasına dayanıklı) + kök kelime (anlamca daha keskin)."""
    chunks, (vc, vw), (Xc, Xw) = index()
    sc = (Xc @ vc.transform([q]).T).toarray().ravel()
    sw = (Xw @ vw.transform([_stem_tokens(q)]).T).toarray().ravel()
    s = 0.8 * sc + 0.2 * sw
    top = np.argsort(-s)[:k]
    return [(chunks[i], float(s[i])) for i in top if s[i] > 0.02]


def _has_credentials() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return bool(os.environ.get("KOKARCA_USE_ANT_PROFILE"))  # `ant auth login` profili kullanılacaksa 1 yapın


def answer(question: str, detection_context: str | None = None, k: int = 4) -> dict:
    hits = retrieve(question, k)
    sources = [{"id": i + 1, "title": c.title, "heading": c.heading, "text": c.text, "source": c.source,
                "score": round(s, 3)} for i, (c, s) in enumerate(hits)]
    if not hits:
        return {"answer": "Bilgi tabanında bu soruyla ilgili bir kayıt bulamadım. Lütfen il/ilçe tarım müdürlüğüne danışın.",
                "sources": [], "mode": "retrieval"}
    if not _has_credentials():
        best = hits[0][0]
        return {"answer": f"**{best.heading}** [1]\n\n{best.text}", "sources": sources, "mode": "retrieval",
                "note": "LLM kapalı: en ilgili bilgi tabanı parçası gösteriliyor. Claude ile özet cevap için "
                        "`ant auth login` (veya ANTHROPIC_API_KEY) ayarlayın."}
    ctx = "\n\n".join(f"[{s['id']}] {s['title']} – {s['heading']}\n{s['text']}" for s in sources)
    user = f"KAYNAKLAR:\n{ctx}\n\n"
    if detection_context:
        user += f"KULLANICININ SON TESPİT SONUCU: {detection_context}\n\n"
    user += f"SORU: {question}"
    try:
        import anthropic
        client = anthropic.Anthropic()
        # Yüklü SDK (0.50) bu alanları henüz tanımadığı için extra_* ile gönderilir:
        #  effort=low -> kısa bilgi-tabanı cevabı için hızlı ve ucuz;
        #  fallbacks=default -> güvenlik sınıflandırıcısı reddederse sunucu uygun modele düşer.
        resp = client.messages.create(model=MODEL, max_tokens=4000, system=SYSTEM,
                                      messages=[{"role": "user", "content": user}],
                                      extra_headers={"anthropic-beta": "server-side-fallback-2026-07-01"},
                                      extra_body={"output_config": {"effort": "low"}, "fallbacks": "default"})
        if resp.stop_reason == "refusal":
            text = "Bu soruya cevap üretilemedi. Lütfen soruyu farklı ifade edin."
        else:
            text = "".join(b.text for b in resp.content if b.type == "text").strip()
        return {"answer": text, "sources": sources, "mode": f"llm:{MODEL}"}
    except Exception as e:  # noqa: BLE001  (ağ yok, kimlik yok, kota vb. -> geri çekil)
        print(f"[rag] Claude çağrısı başarısız: {type(e).__name__}: {e}", file=sys.stderr)
        best = hits[0][0]
        return {"answer": f"**{best.heading}** [1]\n\n{best.text}", "sources": sources, "mode": "retrieval",
                "note": f"LLM çağrısı başarısız ({type(e).__name__}); en ilgili parça gösteriliyor."}


def evaluate_retrieval() -> dict:
    """Küçük soru seti ile geri getirme başarısı (top-1 / top-3 isabet)."""
    qs = [
        ("Samuray arısı ne işe yarar?", "Biyolojik mücadele: samuray arısı"),
        ("Kahverengi kokarcayı nasıl tanırım?", "Nasıl tanınır?"),
        ("Fındıkta zarar ne zaman fark edilir?", "Neden geç fark ediliyor?"),
        ("Tuzak nereye asılmalı?", "Feromon tuzakları"),
        ("Zarar oranı nasıl hesaplanır?", "Zarar oranı nasıl ölçülür?"),
        ("Evime giren kokarcalar ne yapmalıyım?", "Kültürel ve mekanik önlemler"),
        ("Rhaphigaster nebulosa zararlı mı?", "Kahverengi kokarca ile karışan zararsız türler"),
        ("Haftada kaç kokarca yakalanırsa önlem almalıyım?", "Uyarı eşikleri"),
        ("Kokarca kışı nerede geçirir?", "Yaşam döngüsü"),
        ("İlaçlamayı ne zaman yapmalıyım?", "Kimyasal mücadele"),
        ("Yeşil kokarca nedir?", "Yeşil kokarca (Palomena prasina)"),
        ("Uğur böceği faydalı mı?", "Faydalı böcekler – öldürmeyin"),
    ]
    t1 = t3 = 0
    for q, exp in qs:
        hs = [c.heading for c, _ in retrieve(q, 3)]
        t1 += bool(hs) and hs[0] == exp
        t3 += exp in hs
    out = {"n": len(qs), "top1": t1 / len(qs), "top3": t3 / len(qs)}
    print("[rag] geri getirme:", out)
    from .config import OUTPUTS
    import json
    (OUTPUTS / "rag_eval.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "eval":
        evaluate_retrieval()
    else:
        r = answer(" ".join(sys.argv[1:]) or "Samuray arısı ne işe yarar?")
        print(r["answer"])
        for s in r["sources"]:
            print(f"  [{s['id']}] {s['heading']} ({s['score']})")
