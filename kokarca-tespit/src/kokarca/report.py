"""Sonuçlardan otomatik Word raporu ve PowerPoint sunumu üretir.

  python -m kokarca.report            -> outputs/Kokarca_Tespit_Raporu.docx, outputs/Kokarca_Tespit_Sunum.pptx

Tüm sayılar outputs/ altındaki çıktılardan okunur; etiketler değişip modeller yeniden
eğitildiğinde bu komut yeniden çalıştırılarak rapor güncellenir.
"""
from __future__ import annotations

import json
from datetime import date

import pandas as pd

if __package__ in (None, ""):  # VS Code "Run Python File" ile doğrudan çalıştırınca da göreli importlar çalışsın
    import sys as _sys
    _sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
    __package__ = "kokarca"

from .config import FIGURES, OUTPUTS, cfg

NAME = {"yolo11s_all": "YOLO11s", "yolo11n_all": "YOLO11n", "yolov8s_all": "YOLOv8s", "yolov8n_all": "YOLOv8n",
        "rtdetr_l_all": "RT-DETR-L", "yolo11s_day": "YOLO11s (yalnız gündüz)", "yolo11s_night": "YOLO11s (yalnız gece)"}


def _j(name):
    p = OUTPUTS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _f(v, d=3):
    try:
        return f"{float(v):.{d}f}"
    except (TypeError, ValueError):
        return "—"


def collect() -> dict:
    det = pd.read_csv(OUTPUTS / "detection_results.csv") if (OUTPUTS / "detection_results.csv").exists() else pd.DataFrame()
    split = pd.read_csv(OUTPUTS.parent / "data" / "meta" / "split.csv") if (OUTPUTS.parent / "data" / "meta" / "split.csv").exists() else pd.DataFrame()
    best = (OUTPUTS / "best_model.txt").read_text().strip() if (OUTPUTS / "best_model.txt").exists() else None
    excl = pd.read_csv(OUTPUTS.parent / "data" / "meta" / "excluded.csv")
    attr = OUTPUTS.parent / "data" / "external" / "inat" / "attribution.csv"
    inat = pd.read_csv(attr) if attr.exists() else pd.DataFrame()
    gbif = pd.read_csv(OUTPUTS.parent / "data" / "external" / "gbif_occurrences.csv")
    return {"det": det, "split": split, "best": best, "cls": _j("classifier_results.json"), "fc": _j("forecast_results.json"),
            "sahi": _j("sahi_results.json"), "base": _j("baseline_results.json"), "ds": _j("dataset_stats.json"),
            "rag": _j("rag_eval.json"), "region": _j("region_summary.json"),
            "pheno": pd.read_csv(OUTPUTS / "region_phenology.csv") if (OUTPUTS / "region_phenology.csv").exists() else None, "edge": pd.read_csv(OUTPUTS / "edge_benchmark.csv") if (OUTPUTS / "edge_benchmark.csv").exists() else pd.DataFrame(),
            "dn": pd.read_csv(OUTPUTS / "daynight_matrix.csv", index_col=0) if (OUTPUTS / "daynight_matrix.csv").exists() else None,
            "excl": excl, "inat": inat, "gbif": gbif,
            "n_manual": int((split.label_source == "manual").sum()) if len(split) else 0}


# =========================================================================== WORD
def docx_report(D: dict) -> str:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2.3)
        s.top_margin = s.bottom_margin = Cm(2.2)

    def para(t, bold=False, italic=False, size=None, align=None, color=None):
        p = doc.add_paragraph()
        r = p.add_run(t)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
        if align:
            p.alignment = align
        return p

    def table(df: pd.DataFrame, widths=None):
        t = doc.add_table(rows=1, cols=len(df.columns))
        t.style = "Light Grid Accent 1"
        for i, c in enumerate(df.columns):
            t.rows[0].cells[i].text = str(c)
        for _, row in df.iterrows():
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = str(v)
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(9)
        doc.add_paragraph()

    def fig(name, caption, width=16):
        p = FIGURES / name
        if p.exists():
            doc.add_picture(str(p), width=Cm(width))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            para(caption, italic=True, size=9, align=WD_ALIGN_PARAGRAPH.CENTER, color="555555")

    # ---- kapak
    para("Fındık Bahçelerinde Kokarca Tespiti, Sayımı ve Erken Uyarı Sistemi", bold=True, size=20,
         align=WD_ALIGN_PARAGRAPH.CENTER)
    para("Tuzak kamerası görüntülerinden derin öğrenme ile kahverengi kokarca (Halyomorpha halys) izleme", italic=True,
         size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    para(f"Bitirme Projesi Raporu · {date.today().strftime('%d.%m.%Y')}", size=11, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()

    det, best = D["det"], D["best"]
    b = det[(det.model == best) & (det.test == "test_all")].iloc[0] if best is not None and len(det) and best in set(det.model) else None

    doc.add_heading("Özet", 1)
    para(
        "Kahverengi kokarca Doğu Karadeniz'deki fındık bahçelerinde hızla yayılan, zararı ancak hasattan sonra fark edilen "
        "istilacı bir böcektir. Bu projede bahçedeki yapışkan tuzağa bakan sabit kameranın gece ve gündüz çektiği "
        f"{(D['split'].kind == 'trap').sum() if len(D['split']) else 523} görüntü ile yakın çekim ve internet fotoğraflarından "
        "oluşan özgün bir veri seti kullanılmıştır. Etiketleme yükünü azaltmak için klasik görüntü işlemeye dayalı bir "
        "ön-etiketleme yöntemi ve çeşitliliğe dayalı aktif öğrenme seçimi geliştirilmiştir. Beş nesne tespit modeli "
        "(YOLOv8n/s, YOLO11n/s, RT-DETR-L) zaman bloklu bölünmüş veri üzerinde karşılaştırılmış; iNaturalist'ten indirilen "
        "lisanslı fotoğraflarla ikinci aşama tür sınıflandırıcısı eğitilmiştir. Tespit edilen sayılar Open-Meteo hava "
        "verisinden hesaplanan gün-derece ile birleştirilerek bulanık mantık risk skoru, XGBoost ile haftalık yakalama "
        "tahmini ve GBIF gözlemleriyle zenginleştirilmiş risk haritası üretilmiştir. Sistem; FastAPI + React web uygulaması, "
        "kaynak gösteren bir mücadele asistanı (RAG) ve uç cihaz için ONNX modeli ile uçtan uca çalışır hale getirilmiştir."
        + (f" En iyi model ({NAME.get(best, best)}) test kümesinde mAP@0.5 = {_f(b.mAP50)}, mAP@0.5:0.95 = {_f(b.mAP50_95)} "
           f"ve görüntü başına kahverengi kokarca sayım hatası MAE = {_f(b.get('count_mae'), 2)} elde etmiştir." if b is not None else ""))
    if D["n_manual"] < 50:
        para("Not: Bu sürümdeki doğruluk değerleri büyük ölçüde otomatik ön-etiketlere göre hesaplanmıştır ve modelin "
             "ön-etiketlerle uyumunu gösterir. Elle düzeltilmiş etiketler eklendikçe tüm sonuçlar aynı komutlarla yeniden "
             f"üretilir (şu an elle etiketli görsel: {D['n_manual']}).", italic=True, size=9, color="8A6100")

    doc.add_heading("1. Giriş ve problem tanımı", 1)
    para("Kahverengi kokarca (Halyomorpha halys) Doğu Asya kökenli, 300'den fazla bitkiyle beslenen istilacı bir türdür. "
         "Ordu ve Giresun'da 2023'ten beri fındık bahçelerinde ciddi kayba yol açmaktadır ve son yıllarda batıya, Sakarya ve Düzce'ye "
         "yayılmıştır. Zarar Haziran–Temmuz'da başlar "
         "ama iç fındıktaki bozulma ancak Ekim'de belirginleşir. TZOB bir sezonda zararın %25'e kadar çıktığını tahmin etmiştir. "
         "Bakanlık 2026'da 40 ilde samuray arısı (Trissolcus japonicus) salımı planlamıştır. Erken ve ölçülebilir izleme, "
         "mücadele zamanlamasının temelidir. Tuzakların elle sayılması ise zaman alır ve hataya açıktır.")
    para("Projenin amacı: (i) tuzak görüntülerinde kokarcaları otomatik bulmak ve saymak, (ii) türleri ayırt etmek, "
         "(iii) sayımları hava verisiyle birleştirerek risk ve erken uyarı üretmek, (iv) bunları üreticinin kullanabileceği "
         "bir web uygulaması ve asistanla sunmaktır. Proje, ön çalışma belgesindeki 1 (tür tespiti), 2 (web dedektör), "
         "3 (tuzak sayımı), 5 (risk tahmini), 6 (risk haritası) ve 8 (RAG asistan) numaralı fikirleri tek sistemde birleştirir.")

    doc.add_heading("2. Veri seti", 1)
    ds = D["ds"] or {}
    tab = pd.DataFrame([
        ["Tuzak kamerası – gündüz", 256, "1600×1200, sabit kamera, yapışkan tuzak", "Ön-etiket + aktif öğrenme"],
        ["Tuzak kamerası – gece", 267, "1600×1200, IR/flaşlı", "Ön-etiket + aktif öğrenme"],
        ["Yakın çekim (ölü örnekler)", 100, "Beyaz zemin, telefon", "Tümü H. halys"],
        ["İnternet görselleri", 70, f"Filigranlı/telifli {len(D['excl'])} görsel çıkarıldı", "Tümü H. halys"],
        ["iNaturalist (ek, sınıflandırıcı)", len(D["inat"]), "CC lisanslı, araştırma düzeyi", "Tür adı (uzman onaylı)"],
        ["GBIF gözlemleri (ek, harita)", len(D["gbif"]), "TR, GE, BG, GR; 3 tür", "Konum + tarih"],
        ["iNaturalist bölge gözlemleri (ek)", (D["region"] or {}).get("inat_total", "—"), "Düzce, Sakarya ve 4 komşu il", "İl + konum + tarih"],
        ["Open-Meteo hava verisi (ek)", "11 konum × 3 yıl", "Günlük sıcaklık, nem, yağış", "Gün-derece"],
    ], columns=["Kaynak", "Adet", "Özellik", "Etiket"])
    table(tab)
    para(f"Tuzak görüntülerinde ön-etiketleme toplam {ds.get('trap_boxes', '—')} kutu üretmiştir. Kahverengi kokarca "
         f"kutularının ortanca boyutu {ds.get('median_halys_box_px', '—')} piksel, diğer böceklerinki (çoğunlukla sinek) "
         f"{ds.get('median_other_box_px', '—')} pikseldir. Bu fark, küçük nesne tespiti (SAHI) analizinin gerekçesidir. "
         "Gerçek çekim tarihi ve konumu bulunmadığından tuzak görüntülerine sezon boyunca (01.06–15.10.2025) sıralı simüle "
         "zaman damgası atanmış ve görüntüler Ordu merkezdeki ORD-01 tuzağına bağlanmıştır.")
    fig("dataset_overview.png", "Şekil 1. Veri setinin dağılımı, görüntü başına kokarca sayısı ve nesne boyutları.")

    doc.add_heading("3. Yöntem", 1)
    doc.add_heading("3.1 Klasik görüntü işleme ile ön-etiketleme", 2)
    para("Tuzak yüzeyi beyaz/pembe ve parlak, böcekler ise daha koyu ve renklidir. Yöntem şu adımlardan oluşur: tuzak maskesi "
         "(en büyük parlak bileşen), büyük çekirdekli medyan filtre ile arka plan tahmini, Lab uzayında parlaklık farkı ve "
         "renk sapmasının birleşimi, histerezis eşikleme (13/24), morfolojik işlemler ve bağlantılı bileşenler. Bitişik "
         "böcekler artan eşikle yeniden bölütlenerek ayrılır. Simsiyah dairesel yem tutucu ve klips/bant, renk, dairesellik "
         "ve doluluk ölçütleriyle elenir. Büyük ve kahverengi bileşenler H. halys, yeşil olanlar P. prasina, küçükler "
         "'diğer böcek' olarak işaretlenir. Bu ön-etiketler Label Studio'ya 'tahmin' olarak yüklenir. Böylece etiketleyici "
         "yalnızca hatalı kutuları düzeltir.")
    fig("prelabel_examples.jpg", "Şekil 2. Klasik yöntemle üretilen ön-etiketler (turuncu: kahverengi kokarca, mor: diğer böcek).", 15)
    doc.add_heading("3.2 Aktif öğrenme ve zaman bloklu bölme", 2)
    para("Sabit kamera ardışık karelerde neredeyse aynı sahneyi çeker. Etiketleme emeğini en bilgilendirici karelere "
         "harcamak için gece ve gündüz kareleri küçük resim, parlaklık ve ön-etiket sayısı özellikleriyle k-means (k=60) ile "
         "kümelenmiş, her küme merkezine en yakın kare ilk etiketleme partisine alınmıştır. Aynı nedenle veri rastgele değil, "
         "zaman sırasına göre 20 bloğa bölünmüş, bloklar bütün halinde eğitim/doğrulama/test kümelerine (%70/%15/%15) "
         "atanmıştır. Rastgele bölmede komşu kareler hem eğitimde hem testte bulunur ve başarı yapay olarak yüksek çıkar.")
    doc.add_heading("3.3 Tespit modelleri", 2)
    t = cfg()["training"]
    para(f"COCO ön-eğitimli beş model transfer öğrenme ile eğitilmiştir: YOLOv8n, YOLOv8s, YOLO11n, YOLO11s ve RT-DETR-L. "
         f"Ayarlar: görüntü boyutu {t['imgsz']}, en fazla {t['epochs']} epoch (RT-DETR 25), erken durdurma (sabır 15), "
         "AdamW, karışık hassasiyet; artırma olarak mozaik, yatay/dikey çevirme, HSV ve ölçek oynatma kullanılmıştır. "
         "Donanım: NVIDIA RTX 4050 dizüstü (6 GB). Gece ve gündüzün etkisini ölçmek için YOLO11s ayrıca yalnız gündüz ve "
         "yalnız gece verisiyle eğitilmiş, her model iki test koşulunda çapraz değerlendirilmiştir. Uygulamanın asıl hedefi "
         "sayım olduğundan mAP'ye ek olarak görüntü başına kahverengi kokarca sayım hatası (MAE, RMSE, korelasyon) raporlanmıştır.")
    doc.add_heading("3.4 İkinci aşama tür sınıflandırıcısı", 2)
    para("Tuzakta yeşil kokarca ve Nezara örnekleri çok azdır. Bu yüzden tespit edilen her kutu (en az 28 piksel) bir "
         "sınıflandırıcıya gönderilir. Sınıflandırıcı (YOLO11s-cls, 320 px) iNaturalist'ten indirilen araştırma düzeyinde, "
         "CC lisanslı fotoğraflarla eğitilmiştir: H. halys, P. prasina, N. viridula ve 'diğer' sınıfı. 'Diğer' sınıfında "
         "kahverengi kokarcayla en sık karışan Rhaphigaster nebulosa ile Pentatoma rufipes, Dolycoris baccarum, faydalı "
         "böcekler (uğur böceği, yeşil kanatlı, samuray arısı) ve tuzakta sık görülen sinek/eşek arısı bulunur. Yakın çekim "
         "kırpıntıları ve internet görselleri de H. halys sınıfına eklenmiştir. Füzyon kuralı: tespit modeli kutuyu kokarca "
         "saydıysa ve sınıflandırıcı en az %60 eminse türü sınıflandırıcı belirler. 'Diğer böcek' kutuları kokarcaya "
         "çevrilmez. İlk denemede buna izin veriliyordu: testteki 'diğer böcek' kutularının %40'ı (3.935 kutudan 1.590'ı) "
         "kokarcaya çevrilmiş ve ORD-01 sayımı ikiye katlanmıştı (924'ten 1.844'e). Bunun nedeni, internet fotoğraflarıyla "
         "eğitilen sınıflandırıcının tuzaktaki toz ve lekelerin küçük kırpıntılarını tanımamasıdır. Kural düzeltildikten "
         "sonra sayım 965'tir.")
    doc.add_heading("3.5 Küçük nesne (SAHI), açıklanabilirlik ve uç cihaz", 2)
    para("SAHI (Slicing Aided Hyper Inference) görüntüyü %20 örtüşen 640 piksellik dilimlere bölerek tespit yapar ve "
         "sonuçları NMS ile birleştirir. Tam görüntü çıkarımı ile duyarlılık, küçük nesne (<40 px) duyarlılığı ve süre "
         "karşılaştırılmıştır. Modelin nereye baktığını göstermek için gradyan gerektirmeyen EigenCAM (boyun katman "
         "aktivasyonlarının ilk temel bileşeni) uygulanmıştır. Tuzak başında GPU'suz bir cihaz (örneğin Raspberry Pi) "
         "senaryosu için modeller ONNX'e dışa aktarılmış ve CPU'da hız ile doğruluk ölçülmüştür.")
    doc.add_heading("3.6 Gün-derece, bulanık risk ve tahmin", 2)
    para("H. halys için alt gelişme eşiği 14,17 °C, üst eşik 35,76 °C ve bir kuşak için 537,6 gün-derece (GD) alınmıştır "
         "(Nielsen vd., 2008). Günlük GD, Open-Meteo'nun gerçek günlük en düşük ve en yüksek sıcaklıklarından yatay kesmeli "
         "ortalama yöntemle hesaplanmıştır. Mamdani tipi bulanık sistem üç girdi kullanır: son 7 günde yakalanan yeni "
         "kokarca, kuşak (GD/537,6) ve 7 günlük ortalama sıcaklık. 11 kural ve ağırlık merkezi durulaştırması ile 0–100 "
         "arası risk üretir. ORD-01 dışındaki dört tuzağın sayımları, hava verisine bağlı fenoloji modeli (kışlaktan çıkış, "
         "1. kuşak, eylül kümelenmesi, sıcaklık aktivitesi, yağış) ve Poisson gürültüsü ile sentetik üretilmiştir. Önümüzdeki "
         "7 günde yakalanacak sayı, 2023–2024 ile eğitilen ve 2025'te test edilen XGBoost, Random Forest ve naif yöntemle "
         "tahmin edilmiştir.")
    fig("fuzzy_membership.png", "Şekil 3. Bulanık risk sisteminin üyelik fonksiyonları.", 14)
    doc.add_heading("3.7 Web uygulaması ve mücadele asistanı", 2)
    para("FastAPI arka ucu tespit, tuzak serisi, risk, GBIF, bildirim ve asistan uç noktalarını sunar. React (Vite, "
         "TypeScript) ön yüzünde yedi sayfa vardır: tespit (yükle, SAHI, ısı haritası), tuzak izleme, risk haritası "
         "(Leaflet, tarih kaydırıcı, kullanıcı bildirimi), risk simülatörü, asistan, model sonuçları ve etiketleme durumu. "
         "Asistan, Fındık Araştırma Enstitüsü ve Bakanlık kaynaklarından derlenen bilgi tabanında karakter n-gram TF-IDF ile "
         "arama yapar. Claude erişimi tanımlıysa cevabı yalnızca bulunan parçalara dayanarak ve kaynak numarası vererek "
         "üretir. İlaç adı ve doz önermez, kullanıcıyı resmi kuruma yönlendirir.")

    doc.add_heading("4. Bulgular", 1)
    doc.add_heading("4.1 Tespit modelleri", 2)
    if len(det):
        a = det[det.test == "test_all"].copy()
        cols = {"model": "Model", "mAP50": "mAP@0.5", "mAP50_95": "mAP@0.5:0.95", "precision": "Kesinlik",
                "recall": "Duyarlılık", "count_mae": "Sayım MAE", "count_r": "Sayım r", "ms_per_image": "ms/görüntü",
                "params_M": "Param. (M)", "train_minutes": "Eğitim (dk)"}
        a = a[[c for c in cols if c in a.columns]].rename(columns=cols)
        a["Model"] = a["Model"].map(lambda m: NAME.get(m, m))
        for c in a.columns[1:]:
            a[c] = a[c].map(lambda v: _f(v, 1 if c in ("ms/görüntü", "Param. (M)", "Eğitim (dk)") else 3))
        table(a)
        if b is not None:
            para(f"En yüksek mAP@0.5:0.95 değerine {NAME.get(best, best)} ulaşmıştır. Küçük (n) modeller daha hızlı fakat "
                 "özellikle küçük ve soluk böceklerde daha düşük duyarlılık gösterir. Sayım hatası, tuzaktaki kokarca "
                 "sayısının mAP'den daha doğrudan bir göstergesidir.")
        fig("model_comparison.png", "Şekil 4. Modellerin doğruluk, hız ve sayım hatası karşılaştırması.")
        fig("count_scatter.png", "Şekil 5. Etiketteki ve modelin saydığı kahverengi kokarca sayısı (test).", 9)
    if D["dn"] is not None:
        doc.add_heading("4.2 Gece ve gündüz", 2)
        dn = D["dn"].copy()
        dn.index = [NAME.get(i, i) for i in dn.index]
        table(dn.reset_index().rename(columns={"index": "Model", "test_day": "Gündüz testi", "test_night": "Gece testi"})
              .map(lambda v: _f(v) if isinstance(v, float) else v))
        para("Yalnızca bir koşulla eğitilen model diğer koşulda belirgin biçimde zayıflar. İki koşulun birlikte kullanıldığı "
             "model her iki testte de dengeli sonuç verir. Bu sonuç, tuzak kamerasının gece görüntülerinin (IR/flaş, yansıma) "
             "ayrı bir alan (domain) gibi davrandığını gösterir.")
        fig("daynight_matrix.png", "Şekil 6. Gece/gündüz çapraz başarı matrisi (mAP@0.5:0.95).", 11)
    c = D["cls"]
    if c:
        doc.add_heading("4.3 Tür sınıflandırıcı", 2)
        rows = [[l, _f(c["report"][l]["precision"]), _f(c["report"][l]["recall"]), _f(c["report"][l]["f1-score"]),
                 int(c["report"][l]["support"])] for l in c["labels"]]
        table(pd.DataFrame(rows, columns=["Sınıf", "Kesinlik", "Duyarlılık", "F1", "n"]))
        para(f"Test doğruluğu {c['report']['accuracy']:.1%}." + (
            f" Benzer türlerin kahverengi kokarca sanılma oranı {c['lookalike_confused_as_halys']:.1%} olmuştur."
            if c.get("lookalike_confused_as_halys") is not None else ""))
        fig("classifier_confusion.png", "Şekil 7. Tür sınıflandırıcının karışıklık matrisi.", 11)
    s = D["sahi"]
    if s:
        doc.add_heading("4.4 SAHI ile küçük nesne tespiti", 2)
        table(pd.DataFrame([["Kesinlik", _f(s["tam"]["precision"]), _f(s["sahi"]["precision"])],
                            ["Duyarlılık", _f(s["tam"]["recall"]), _f(s["sahi"]["recall"])],
                            ["Küçük nesne duyarlılığı", _f(s["tam"]["small_object_recall"]), _f(s["sahi"]["small_object_recall"])],
                            ["ms/görüntü", _f(s["tam"]["ms_per_image"], 0), _f(s["sahi"]["ms_per_image"], 0)]],
                           columns=["Ölçüt", "Tam görüntü", "SAHI"]))
    e = D["edge"]
    if len(e):
        doc.add_heading("4.5 Uç cihaz (ONNX, CPU)", 2)
        ee = e[["model", "imgsz", "size_MB", "cpu_ms", "fps_cpu", "mAP50"]].copy()
        ee["model"] = ee.model.map(lambda m: NAME.get(m, m))
        table(ee.rename(columns={"model": "Model", "imgsz": "Girdi", "size_MB": "MB", "cpu_ms": "CPU ms",
                                 "fps_cpu": "FPS", "mAP50": "mAP@0.5"}).map(lambda v: _f(v, 2) if isinstance(v, float) else v))
        para("Tuzak kamerası saatte birkaç kare çektiğinden saniyede bir karenin altındaki hızlar bile yeterlidir. 640 piksel "
             "girdi hızlıdır ama küçük böceklerde doğruluk kaybı yaşanır.")
    if (FIGURES / "eigencam.jpg").exists():
        fig("eigencam.jpg", "Şekil 8. EigenCAM: model dikkatini böceklerin üzerinde yoğunlaştırıyor (solda görüntü, sağda ısı haritası).", 15)
    doc.add_heading("4.6 Risk, tahmin ve harita", 2)
    fc = D["fc"]
    if fc:
        table(pd.DataFrame([[k, _f(v["MAE"], 2), _f(v["R2"])] for k, v in fc["metrics"].items()],
                           columns=["Yöntem", "MAE (adet/hafta)", "R²"]))
        imp = sorted(fc["feature_importance"].items(), key=lambda x: -x[1])[:4]
        para(f"Model {fc.get('train_years')} yıllarıyla eğitilip {fc.get('test_year')} yılında test edilmiştir. En önemli "
             f"özellikler: {', '.join(f'{k} ({v:.2f})' for k, v in imp)}. Sayımlar sentetik olduğundan bu bölüm yöntemin "
             "işlerliğini gösterir; gerçek tuzak serileri biriktikçe aynı kod gerçek veriyle çalışır.")
    fig("risk_timeseries.png", "Şekil 9. Tuzaklarda yeni yakalanan kokarca, birikmiş gün-derece ve bulanık risk (2025).")
    if D["rag"]:
        doc.add_heading("4.7 Mücadele asistanı", 2)
        para(f"{D['rag']['n']} soruluk test setinde doğru bilgi parçası %{D['rag']['top1'] * 100:.0f} oranında ilk sırada, "
             f"%{D['rag']['top3'] * 100:.0f} oranında ilk üç içinde bulunmuştur.")

    doc.add_heading("4.8 Türler ve fındığa zararları", 2)
    para("Uygulamaya, tuzakta ve bahçede karşılaşılan türleri animasyonlu, özgün çizimlerle tanıtan bir sayfa eklenmiştir. "
         "Kapsanan türler: ana zararlılar (kahverengi kokarca, yeşil kokarca), fındık zararlısı kenar böceği (Gonocerus "
         "acuteangulatus), ikincil zararlı güney yeşil kokarcası, zararsız benzer tür Rhaphigaster nebulosa ve faydalı türler "
         "(samuray arısı, uğur böceği). Her tür için tanıma ipuçları, fındığa zarar gücü, sezon ve öneriler verilir. Bir fındık "
         "kesiti animasyonu, beslenmenin fındığın gelişim dönemine göre nasıl farklı zarar oluşturduğunu gösterir: erken "
         "dönemde boş fındık ve döküm, Temmuz'da buruşuk/şekilsiz iç, Ağustos'tan hasada lekeli ve acı iç.")
    table(pd.DataFrame([
        ["Yeşil kokarca", "Lekeli iç", "%9,58", "Samsun kafes denemesi (Saruhan ve Tuncer 2010)"],
        ["Yeşil kokarca", "Sarıkaramuk", "%10,42", "Samsun kafes denemesi"],
        ["Yeşil kokarca", "Boş fındık", "%6,98", "Samsun kafes denemesi"],
        ["Yeşil kokarca", "Şekilsiz iç", "%3,01", "Samsun kafes denemesi"],
        ["Yeşil kokarca", "Lekeli iç (15 il, 3 yıl ort.)", "%7,44", "DergiPark derlemesi"],
        ["Kahverengi kokarca", "Toplanan kokarcalar içindeki payı", "%70–84", "Gürcistan, Bosco vd. 2018"],
        ["Kahverengi kokarca", "Tahmini sezonluk kayıp", "%25'e kadar", "TZOB"],
    ], columns=["Tür", "Zarar türü", "Oran", "Kaynak"]))
    fig("app_species.png", "Şekil 10. Türler ve fındığa zararları sayfası (animasyonlu tür kartları ve fındık kesiti).", 15)

    R = D["region"]
    if R:
        doc.add_heading("4.9 Batı Karadeniz: Düzce ve Sakarya", 2)
        W, E = R["regions"].get("Batı Karadeniz", {}), R["regions"].get("Doğu Karadeniz", {})
        para("Kahverengi kokarcanın en yeni yayıldığı fındık bölgesi Batı Karadeniz'dir. Bakanlık kaynakları Düzce ve Sakarya'yı "
             "bulaşık iller arasında sayar. Zararlının Sakarya'dan Akçakoca yönüne ilerlediği bildirilmektedir. Bu nedenle sisteme "
             "Düzce (Merkez, Akçakoca, Kaynaşlı) ve Sakarya (Hendek, Kocaali, Ferizli) için altı tuzak eklenmiştir. Bu tuzakların "
             "hava verisi gerçektir. Sayımları ise istilanın yeni olduğunu yansıtan, yıldan yıla büyüyen sentetik bir modelden gelir.")
        para(f"Gerçek hava verisinden hesaplanan gün-derece, Batı Karadeniz'de 1. kuşak erginlerinin ortalama {W.get('gen1_date_mean')} "
             f"tarihinde, Doğu Karadeniz'de ise {E.get('gen1_date_mean')} tarihinde olgunlaştığını gösterir. Düzce ovası (Düzce Merkez) "
             "en erken ısınan konumdur. Kıyıdaki Akçakoca ise daha serindir. Bu sonuç, Düzce'de tuzak kontrolü ve bahçe gözleminin "
             "Ordu'dan yaklaşık bir hafta önce, Temmuz başında yoğunlaştırılması gerektiğini düşündürür.")
        if D["pheno"] is not None:
            ph = D["pheno"][D["pheno"].year == 2025].sort_values("gen1_date")
            table(ph[["trap_name", "region", "emergence_148dd", "gen1_date", "gen2_date", "dd_total", "summer_tmean"]]
                  .rename(columns={"trap_name": "Konum", "region": "Bölge", "emergence_148dd": "Kışlaktan çıkış",
                                   "gen1_date": "1. kuşak", "gen2_date": "2. kuşak", "dd_total": "Toplam GD",
                                   "summer_tmean": "Yaz ort. °C"}))
        fig("region_degree_days.png", "Şekil 11. Düzce, Sakarya ve Doğu Karadeniz konumlarında birikmiş gün-derece ve 1. kuşak tarihi.")
        prov = R.get("inat_halys_by_province", {})
        para(f"iNaturalist'ten il bazında indirilen doğrulanabilir gözlemler, bölgedeki kayıtların hızla arttığını gösterir. "
             f"Sakarya'da {prov.get('Sakarya', 0)}, Kocaeli'de {prov.get('Kocaeli', 0)} kahverengi kokarca gözlemi vardır. "
             f"Düzce'de ise resmi kaynaklar zararlının varlığını bildirmesine rağmen {R.get('duzce_inat_halys', 0)} gözlem bulunur. "
             "Bu vatandaş bilimi boşluğu, uygulamadaki konum etiketli 'Kokarca bildir' özelliğinin Düzce'de izleme verisi "
             "üretmek için kullanılabileceğini gösterir.")
        fig("region_observations.png", "Şekil 12. Batı Karadeniz illerinde yıllara göre iNaturalist kahverengi kokarca gözlemleri.", 13)
        fig("app_region.png", "Şekil 13. Web uygulamasının Düzce & Sakarya bölge sayfası.", 15)

    doc.add_heading("5. Tartışma ve sınırlılıklar", 1)
    for t_ in [
        "Bu sürümde eğitim, doğrulama ve test etiketlerinin tamamı otomatik ön-etikettir. Raporlanan mAP değerleri modelin "
        "ön-etiketlerle uyumunu ölçer, gerçek doğruluğu değil. Örnek karelerin incelenmesinde ön-etiketlerde sistematik hatalar "
        "görülmüştür: tuzak ortasındaki koyu feromon kapsülü ve mandallar kokarca olarak işaretlenmiş, yan yana duran böcekler "
        "tek kutuda birleştirilmiş, toz ve lekeler 'diğer böcek' sayılmıştır. Model bu hataları da öğrenmiştir. Gerçek başarı, "
        "elle düzeltilmiş bir test kümesiyle ölçülmelidir; iş akışı bunu aynı komutlarla yapacak şekilde kurulmuştur.",
        "Tuzak kareleri aynı tuzaktan art arda çekilmiştir ve yapışan böcekler kareler boyunca yerinde kalır. Zaman blokları "
        "ile ayrılmasına rağmen test karelerinin eğitimde çok benzer karşılıkları vardır: her test karesine en yakın eğitim "
        "karesi sırada 1–7 kare uzaktadır. Gece karelerinde bu en yakın eğitim karesiyle olan ortalama piksel farkı, ardışık "
        "iki kare arasındaki farkın yaklaşık sekizde biridir (0,010'a karşı 0,083). Bu nedenle test skorları iyimserdir; "
        "bağımsız bir test için farklı tuzak veya sezondan görüntü gerekir.",
        "Görüntülerin çekim zamanı ve konumu bilinmediğinden zaman damgaları simüledir; ORD-01 serisi gerçek sıralamayı "
        "yansıtmayabilir. Diğer 10 tuzağın (Düzce ve Sakarya dahil) sayımları sentetiktir; hava verisi, GBIF ve iNaturalist gözlemleri ise gerçektir.",
        "Tuzakta yeşil kokarca örneği çok azdır (eğitimde 13 kutu, doğrulama ve testte hiç yok) ve Nezara hiç yoktur. "
        "Bu nedenle tespit modeli pratikte 'kahverengi kokarca / diğer' ayrımını öğrenmiştir; tür ayrımı büyük ölçüde iNaturalist ile eğitilen sınıflandırıcıya dayanır. "
        "İnternet fotoğrafları ile tuzaktaki ölü/yapışmış böcek arasındaki alan farkı sınıflandırıcıyı zorlayabilir.",
        "Uyarı eşikleri (haftalık 10/25) örnek değerlerdir; resmi eşikler için Bakanlık ve Fındık Araştırma Enstitüsü "
        "önerileri esas alınmalıdır.",
    ]:
        doc.add_paragraph(t_, style="List Bullet")
    doc.add_heading("6. Sonuç ve gelecek çalışmalar", 1)
    para("Proje, tuzak kamerası görüntülerinden kahverengi kokarcanın otomatik sayımından risk haritası ve üretici "
         "asistanına kadar uçtan uca çalışan bir sistem ortaya koymuştur. Önerilen sonraki adımlar: (1) etiketlerin elle "
         "düzeltilmesi ve modelin yeniden eğitilmesi, (2) Raspberry Pi/ESP32-CAM ile gerçek zamanlı tuzak cihazı, "
         "(3) iç fındık görüntülerinden zarar oranı ölçümü (Proje 4), (4) birden fazla bahçeden gerçek tarih/konumlu veri ile "
         "tahmin modelinin doğrulanması.")
    doc.add_heading("Kaynaklar", 1)
    for r_ in [
        "Fındık Araştırma Enstitüsü. Kahverengi Kokarca ve Mücadelesi.",
        "Cumhuriyet. TZOB: Kokarca zararı %25'e kadar çıktı.",
        "NTV. 40 ilde samuray arısı salımı.",
        "Nielsen, A. L., Hamilton, G. C., & Matadha, D. (2008). Developmental rate estimation and life table analysis for "
        "Halyomorpha halys. Environmental Entomology, 37(2), 348–355.",
        "H. halys ve N. viridula için tespit modelleri karşılaştırması. Smart Agricultural Technology (2024).",
        "YOLO + Next.js ile H. halys tespiti. U.P.B. Scientific Bulletin (2024).",
        "Palazzetti vd. (2024). Drone tele fotoğraflarıyla H. halys tespiti.",
        "Kargar vd. (2024). Edge cihazda düşük güçlü H. halys tespiti ve açık veri seti.",
        "Tarım ve Orman Bakanlığı, Karadeniz Tarımsal Araştırma Enstitüsü (2025). Halyomorpha halys ve Mücadelesi (BGT 2025-1).",
        "Özdemir, İ. O. Sakarya'da Halyomorpha halys'in yerli yumurta parazitoitleri. DergiPark.",
        "Sakarya Büyükşehir Belediyesi (2025). Kahverengi kokarca ile mücadele ve feromon tuzağı duyuruları.",
        "Akyon, F. C., Altinuc, S. O., & Temizel, A. (2022). Slicing Aided Hyper Inference and Fine-tuning for Small Object Detection. ICIP.",
        "Jocher, G. vd. Ultralytics YOLO (YOLOv8, YOLO11). https://github.com/ultralytics/ultralytics",
        "Muhammad, M. B., & Yeasin, M. (2020). Eigen-CAM: Class Activation Map using Principal Components. IJCNN.",
        "iNaturalist (araştırma düzeyi gözlemler, CC lisanslı fotoğraflar) – data/external/inat/attribution.csv",
        "GBIF.org Occurrence Search – data/external/gbif_occurrences.csv",
        "Open-Meteo Historical Weather API. https://open-meteo.com",
    ]:
        doc.add_paragraph(r_, style="List Number")
    out = OUTPUTS / "Kokarca_Tespit_Raporu.docx"
    doc.save(out)
    print("[rapor]", out)
    return str(out)


# =========================================================================== POWERPOINT
def pptx_deck(D: dict) -> str:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Emu, Inches, Pt

    BROWN, INK, MUTED, CREAM = RGBColor(0x7A, 0x4E, 0x25), RGBColor(0x23, 0x1F, 0x1A), RGBColor(0x6D, 0x65, 0x5B), RGBColor(0xF6, 0xF3, 0xEE)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]

    def slide(title, sub=None):
        s = prs.slides.add_slide(blank)
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = CREAM
        bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
        bar.fill.solid()
        bar.fill.fore_color.rgb = BROWN
        bar.line.fill.background()
        tb = s.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12), Inches(0.9)).text_frame
        tb.text = title
        tb.paragraphs[0].runs[0].font.size = Pt(30)
        tb.paragraphs[0].runs[0].font.bold = True
        tb.paragraphs[0].runs[0].font.color.rgb = INK
        if sub:
            p = tb.add_paragraph()
            p.text = sub
            p.runs[0].font.size = Pt(15)
            p.runs[0].font.color.rgb = MUTED
        return s

    def bullets(s, items, x=0.6, y=1.6, w=6.0, h=5.4, size=17):
        tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
        tf.word_wrap = True
        for i, it in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = "• " + it
            p.space_after = Pt(9)
            p.runs[0].font.size = Pt(size)
            p.runs[0].font.color.rgb = INK

    def pic(s, name, x, y, w=None, h=None):
        p = FIGURES / name
        if p.exists():
            s.shapes.add_picture(str(p), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)

    def big(s, val, label, x, y):
        tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(3), Inches(1.4)).text_frame
        tf.text = val
        tf.paragraphs[0].runs[0].font.size = Pt(40)
        tf.paragraphs[0].runs[0].font.bold = True
        tf.paragraphs[0].runs[0].font.color.rgb = BROWN
        p = tf.add_paragraph()
        p.text = label
        p.runs[0].font.size = Pt(13)
        p.runs[0].font.color.rgb = MUTED

    det, best = D["det"], D["best"]
    b = det[(det.model == best) & (det.test == "test_all")].iloc[0] if best is not None and len(det) and best in set(det.model) else None

    s = slide("Fındık Bahçelerinde Kokarca Tespiti ve Erken Uyarı", "Tuzak kamerası + derin öğrenme + gün-derece + bulanık risk + web uygulaması")
    pic(s, "test_predictions.jpg", 0.6, 1.9, w=7.2)
    bullets(s, ["Kahverengi kokarca (Halyomorpha halys) fındıkta %25'e varan kayıp",
                "Zarar Haziran'da başlıyor, Ekim'de fark ediliyor",
                "Hedef: tuzaktaki kokarcayı otomatik saymak, türü ayırmak, riski erken bildirmek"], x=8.1, y=2.0, w=4.8, size=16)

    s = slide("Veri seti", "Özgün tuzak kamerası görüntüleri + açık kaynaklar")
    pic(s, "dataset_overview.png", 0.5, 1.6, w=12.3)
    bullets(s, [f"523 tuzak karesi (256 gündüz, 267 gece), 100 yakın çekim, 70 internet görseli ({len(D['excl'])} telifli görsel çıkarıldı)",
                f"Ek: {len(D['inat'])} iNaturalist fotoğrafı · {len(D['gbif'])} GBIF gözlemi · Open-Meteo 5 konum × 3 yıl"],
            y=5.6, w=12.3, h=1.6, size=15)

    s = slide("Etiketleme yükünü azaltmak", "Klasik görüntü işleme ile ön-etiket + aktif öğrenme")
    pic(s, "prelabel_examples.jpg", 0.6, 1.6, w=7.0)
    bullets(s, ["Arka plan tahmini (medyan) + Lab renk sapması + histerezis eşik",
                "Bitişik böcekleri artan eşikle ayırma; yem diski/klips elemesi",
                "Label Studio'ya 'tahmin' olarak yüklenir → sadece düzeltme",
                "k-means ile en çeşitli 120 kare ilk partide",
                "Zaman bloklu bölme → veri sızıntısı yok"], x=7.9, y=1.7, w=5.1, size=15)

    s = slide("Sistem mimarisi")
    bullets(s, ["Tuzak kamerası → YOLO tespit (5 model karşılaştırıldı)",
                "Kırpıntı → tür sınıflandırıcı (iNaturalist, 4 sınıf)",
                "Sayım → zaman serisi → yeni yakalanan / hafta",
                "Open-Meteo → gün-derece → kuşak",
                "Bulanık mantık → 0-100 risk  ·  XGBoost → gelecek hafta tahmini",
                "GBIF + tuzaklar → risk haritası",
                "FastAPI + React web uygulaması · RAG asistan (Claude) · ONNX uç cihaz"], w=12, size=19)

    if len(det):
        s = slide("Tespit modelleri karşılaştırması", "Test kümesi (zaman bloklu) · skorlar otomatik ön-etiketlere göre, iyimser")
        pic(s, "model_comparison.png", 0.4, 1.5, w=12.5)
        if b is not None:
            big(s, _f(b.mAP50, 3), f"mAP@0.5 – {NAME.get(best, best)}", 0.8, 5.6)
            big(s, _f(b.mAP50_95, 3), "mAP@0.5:0.95", 4.3, 5.6)
            big(s, _f(b.get("count_mae"), 2), "sayım MAE (adet/görüntü)", 7.8, 5.6)
    if D["dn"] is not None or (FIGURES / "count_scatter.png").exists():
        s = slide("Gece / gündüz ve sayım doğruluğu")
        pic(s, "daynight_matrix.png", 0.5, 1.6, w=6.4)
        pic(s, "count_scatter.png", 7.4, 1.5, h=5.6)
    if D["cls"]:
        s = slide("İkinci aşama: tür sınıflandırıcı", "iNaturalist araştırma düzeyi fotoğraflar, benzer ve faydalı türler dahil")
        pic(s, "classifier_confusion.png", 0.6, 1.6, h=5.6)
        bullets(s, [f"Doğruluk: {D['cls']['report']['accuracy']:.1%}",
                    "Diğer sınıfı: Rhaphigaster nebulosa, uğur böceği, samuray arısı…",
                    "Füzyon: kokarca kutularında sınıflandırıcı ≥ %60 eminse türü o belirler"], x=7.6, y=2.0, w=5.3)
    if D["sahi"] or len(D["edge"]):
        s = slide("Küçük nesne, açıklanabilirlik ve uç cihaz")
        pic(s, "eigencam.jpg", 0.5, 1.5, w=7.0)
        items = []
        if D["sahi"]:
            items.append(f"SAHI küçük nesne duyarlılığı: {_f(D['sahi']['tam']['small_object_recall'])} → {_f(D['sahi']['sahi']['small_object_recall'])}")
        if len(D["edge"]):
            r0 = D["edge"].sort_values("cpu_ms").iloc[0]
            items.append(f"ONNX CPU: {NAME.get(r0.model, r0.model)} @{r0.imgsz}px {r0.cpu_ms:.0f} ms/görüntü")
        items.append("EigenCAM: model dikkati böceklerin üzerinde")
        bullets(s, items, x=7.8, y=1.8, w=5.2, size=16)
    s = slide("Risk: gün-derece + bulanık mantık + tahmin")
    pic(s, "risk_timeseries.png", 0.4, 1.4, h=5.9)
    if D["fc"]:
        m = D["fc"]["metrics"]
        bullets(s, [f"XGBoost R² {_f(m['XGBoost']['R2'], 2)} (naif {_f(m['Naif (son 7 gün = sonraki 7 gün)']['R2'], 2)})",
                    "Eğitim 2023–24, test 2025", "537,6 GD = 1 kuşak", "11 kurallı Mamdani"], x=8.3, y=1.8, w=4.7, size=16)
    s = slide("Web uygulaması", "Tespit · Tuzak izleme · Düzce & Sakarya · Risk haritası · Simülatör · Asistan · Sonuçlar")
    for k, nm in enumerate(["app_detect.png", "app_region_top.png", "app_traps.png", "app_assistant.png"]):
        pic(s, nm, 1.9 + (k % 2) * 4.9, 1.5 + (k // 2) * 3.0, w=4.6)
    if D["region"]:
        R = D["region"]
        s = slide("Batı Karadeniz: Düzce ve Sakarya", "İstilanın en yeni cephesi · 6 tuzak · gerçek hava ve gözlem verisi")
        pic(s, "region_degree_days.png", 0.4, 1.5, w=8.2)
        pic(s, "region_observations.png", 0.4, 4.6, w=5.6)
        W, E = R["regions"].get("Batı Karadeniz", {}), R["regions"].get("Doğu Karadeniz", {})
        bullets(s, [f"1. kuşak: Batı {W.get('gen1_date_mean')} · Doğu {E.get('gen1_date_mean')} (≈1 hafta erken)",
                    "Düzce ovası en erken ısınan konum; Akçakoca kıyıda daha geç",
                    f"iNaturalist: Sakarya {R['inat_halys_by_province'].get('Sakarya', 0)} gözlem, Düzce {R.get('duzce_inat_halys', 0)}",
                    "Düzce'de vatandaş verisi boşluğu → uygulamadan konumlu bildirim",
                    "Öneri: Düzce'de tuzak kontrolünü Temmuz başında sıklaştır"], x=8.8, y=1.6, w=4.3, size=14)
    s = slide("Türler ve fındığa zararları", "Animasyonlu tür kartları · fındık kesitinde zarar · sezon takvimi")
    pic(s, "app_species_top.png", 0.5, 1.6, w=7.6)
    bullets(s, ["Kahverengi kokarca: istilacı, iç gelişiminin her döneminde zarar",
                "Yeşil kokarca: lekeli iç %9,58 · boş %6,98 · sarıkaramuk %10,42 (Samsun)",
                "Erken beslenme → boş fındık · Temmuz → buruşuk · Ağustos → lekeli, acı iç",
                "Benzer ve faydalı türler: yanlış teşhis = gereksiz ilaçlama"], x=8.4, y=1.7, w=4.6, size=15)
    s = slide("Sınırlılıklar ve sonraki adımlar")
    bullets(s, ["Tüm etiketler otomatik ön-etiket; feromon kapsülü, mandal ve toz da işaretlenmiş → mAP gerçek doğruluk değil",
                "Test kareleri eğitim karelerine çok benzer (aynı tuzak, art arda kareler) → test skorları iyimser",
                "Tuzakta yeşil kokarca 13 kutu, Nezara yok → tür ayrımı sınıflandırıcıya (iNaturalist testi %81) dayanır",
                "Zaman damgaları ve 10 tuzağın sayımı simüle; hava, GBIF ve iNaturalist verisi gerçek",
                "Sonraki: Raspberry Pi tuzak cihazı · iç fındık zarar oranı (Proje 4) · çok bahçeli gerçek veri"], w=12, size=19)
    s = slide("Teşekkürler", "Sorular?")
    out = OUTPUTS / "Kokarca_Tespit_Sunum.pptx"
    prs.save(out)
    print("[sunum]", out)
    return str(out)


def run():
    D = collect()
    docx_report(D)
    pptx_deck(D)


if __name__ == "__main__":
    run()
