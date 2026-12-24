# Kokarca Dedektörü – Fındık bahçelerinde kokarca tespiti, sayımı ve erken uyarı

Tuzak kamerası görüntülerinden kahverengi kokarcayı (*Halyomorpha halys*) ve diğer kokarca türlerini bulan, sayan,
hava verisiyle risk hesaplayan ve sonucu bir web uygulaması ve mücadele asistanıyla sunan bitirme projesi.

Ön çalışma belgesindeki fikirlerden **1** (tür tespiti), **2** (web dedektör), **3** (tuzak sayımı ve erken uyarı),
**5** (risk tahmini), **6** (risk haritası), **7** (küçük nesne / SAHI) ve **8** (RAG asistan) tek sistemde birleştirildi.

## Neler var?

| Bileşen | Dosya | Açıklama |
|---|---|---|
| Veri envanteri | `src/kokarca/dataset.py` | 693 görüntü (523 tuzak, 100 yakın çekim, 70 internet). Kopya ve telifli görseller elenir, simüle zaman damgası atanır. |
| Ön-etiketleme | `src/kokarca/prelabel.py` | Klasik görüntü işleme ile otomatik kutular (arka plan, Lab renk, histerezis, bitişik böcek ayırma). |
| Etiketleme | `src/kokarca/labelstudio.py` | Label Studio görevleri (ön-etiketli), aktif öğrenme seçimi, içe/dışa aktarma, Roboflow paketi. |
| YOLO veri seti | `src/kokarca/yolo_data.py` | Zaman bloklu eğitim/doğrulama/test bölmesi (sızıntısız), gece/gündüz alt kümeleri. |
| Tespit modelleri | `src/kokarca/train.py` | YOLO11n/s, YOLOv8n/s, RT-DETR-L karşılaştırması; gece/gündüz çapraz deneyi; sayım hatası. |
| Tür sınıflandırıcı | `src/kokarca/classifier.py` | iNaturalist fotoğraflarıyla YOLO11s-cls (H. halys, P. prasina, N. viridula, diğer). |
| Çıkarım | `src/kokarca/infer.py` | Tespit + tür füzyonu, SAHI, uyarı düzeyi ve öneri. |
| **Ağaç modeli** | `src/kokarca/stage_data.py`, `tree_data.py`, `tree_train.py` | Dal ve yaprak üzerindeki böcek için **ayrı** YOLO11 modeli (4 tür + yumurta kümesi). Tuzak modellerine dokunmaz. |
| **Ağaç tara** | `src/kokarca/tree_scan.py` | Dal videosunda kamera hareketini izler, aynı böceği bir kez sayar, ağaç başına sayı verir. |
| **Bahçe haritası, uyarılar** | `backend/orchard.py` | Ağaç başına sayım kaydı, yoğunluk haritası, risk ve yoğunluk uyarıları (SQLite). |
| **Bugün, günlük, rapor, yedek** | `backend/orchard.py`, `frontend/src/pages/` (`Today`, `Journal`, `OrchardReport`, `Settings`) | Öncelikli ağaç listesi, tuzak/mücadele/gözlem günlüğü, yazdırılabilir bahçe raporu, Excel (CSV) ve JSON yedek. |
| **Çekim kalitesi** | `src/kokarca/quality.py`, `frontend/src/lib/quality.ts` | Bulanık, karanlık ya da uzak fotoğrafta uyarır. |
| Etiket denetimi | `src/kokarca/review.py` | Tuzak test karelerinin gözden geçirilmiş etiketleriyle yeniden ölçüm. |
| Fındık içi hasarı (deneme) | `src/kokarca/kernel_xray.py` | Açık röntgen verisiyle ön deneme; uygulamada yoktur. |
| Analizler | `src/kokarca/analysis.py` | Şekiller, SAHI, EigenCAM, ONNX/CPU hız testi, klasik CV ve YOLO kıyası. |
| Zaman serisi | `src/kokarca/timeseries.py` | Tuzak karelerindeki sayımdan günlük yeni yakalama. |
| Risk | `src/kokarca/risk.py` | Gün-derece, bulanık mantık risk (11 kural), XGBoost haftalık tahmin, folium haritası. 11 tuzak: Ordu, Giresun, Samsun, Trabzon, **Düzce** (Merkez, Akçakoca, Kaynaşlı), **Sakarya** (Hendek, Kocaali, Ferizli). |
| Düzce & Sakarya | `src/kokarca/region.py` | Batı Karadeniz bölge analizi: kuşak takvimi (gerçek hava verisi), il bazında iNaturalist gözlemleri, Doğu Karadeniz ile karşılaştırma. |
| Asistan (RAG) | `src/kokarca/rag.py`, `docs/bilgi_tabani/` | Kaynak gösteren soru-cevap; Claude erişimi varsa özet cevap üretir. |
| Rapor | `src/kokarca/report.py` | Word raporu ve PowerPoint sunumu sonuçlardan otomatik üretilir. |
| Web | `backend/app.py`, `frontend/` | FastAPI + React: bugün, tespit, ağaç tara, bahçe haritası, günlük, geçmiş, türler, tuzak izleme, Düzce & Sakarya, risk haritası, simülatör, asistan, sonuçlar, etiketleme, kılavuz, ayarlar. |
| Android | `../mobil/` | Aynı arayüz, internetsiz sayım, bildirim. Ayrıntı: `../mobil/MOBIL.md`. |

Genel tanıtım ve ekran görüntüleri: [`../README.md`](../README.md).

## Kurulum

```powershell
pip install torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cu118
```
```powershell
pip install -r requirements.txt
```
```powershell
npm --prefix frontend install
```

Tüm Python komutları proje kökünden ve `PYTHONPATH=src` ile çalışır:

```powershell
$env:PYTHONPATH = "src"
```

## Web uygulamasını çalıştırma

```powershell
powershell -ExecutionPolicy Bypass -File tools\start_app.ps1
```

Tarayıcıda **http://localhost:8000** adresini açın. Geliştirme modu için iki terminal kullanın:
`python -m uvicorn backend.app:app --port 8000` ve `npm --prefix frontend run dev` (http://localhost:5173).

### Asistanda Claude kullanmak (isteğe bağlı)

Asistan kimlik bilgisi olmadan da çalışır: en ilgili bilgi tabanı parçasını kaynağıyla gösterir. Claude'un kaynaklara
dayanarak özet cevap yazması için bir kez tarayıcıyla giriş yapın, sonra uygulamayı başlatmadan önce değişkeni ayarlayın:

```powershell
ant auth login
```
```powershell
$env:KOKARCA_USE_ANT_PROFILE = "1"
```

Bu giriş claude.ai hesabından ayrı bir Claude Console hesabı ister ve kullanım o Console kuruluşuna faturalanır.
Alternatif olarak `ANTHROPIC_API_KEY` ortam değişkeni de kullanılabilir. Kullanılan model `claude-opus-5-5`;
değiştirmek için `KOKARCA_LLM_MODEL` ortam değişkenini ayarlayın.

## Etiketleme (Label Studio)

1. `powershell -ExecutionPolicy Bypass -File tools\label_studio.ps1` komutunu çalıştırın. Label Studio http://localhost:8080 adresinde açılır.
2. Hesap oluşturun ve yeni proje açın. *Labeling Setup → Code* bölümüne `data\labelstudio\label_config.xml` içeriğini yapıştırın.
3. *Settings → Cloud Storage → Add Source Storage → Local files* adımında yol olarak `<proje>\data\images` girin.
   *Treat every bucket object as a source file* seçeneğini **kapatın**, kaydedin ve Sync yapmayın.
4. *Import* ile `data\labelstudio\tasks_batch1.json` dosyasını yükleyin (290 görev). İkinci parti `tasks_batch2.json` dosyasıdır.
5. Kutuları düzeltin. Kısayollar: **1** kahverengi kokarca, **2** yeşil kokarca, **3** Nezara, **4** diğer böcek.
   Bulanık ya da etiketlenemez görseli işaretleyin.
6. *Export → JSON* ile dışa aktarın, sonra:
   ```powershell
   python -m kokarca.labelstudio import indirilen_dosya.json
   ```
7. Her şeyi yeniden üretmek için:
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\retrain.ps1
   ```
   Hızlı deneme için `-Quick` ekleyin; bu yalnız YOLO11s'i eğitir.

**Roboflow** tercih ederseniz `python -m kokarca.labelstudio roboflow` komutu `data\labelstudio\roboflow_upload.zip`
(ön-etiketli YOLO formatı) üretir. Roboflow'dan *YOLOv8* formatında dışa aktarıp
`python -m kokarca.labelstudio import-yolo <klasör>` ile geri alın.

## Hattı baştan çalıştırma

```powershell
python -m kokarca.download all        # iNaturalist, GBIF, Open-Meteo, Düzce–Sakarya gözlemleri
python -m kokarca.dataset             # envanter
python -m kokarca.prelabel            # ön-etiketler
python -m kokarca.labelstudio export  # Label Studio görevleri
python -m kokarca.yolo_data           # YOLO veri setleri
cd tools\weights; python -m kokarca.train all; cd ..\..
python -m kokarca.classifier all
python -m kokarca.timeseries
python -m kokarca.risk
python -m kokarca.region
python -m kokarca.analysis all
python -m kokarca.report
```

### Düzeltilmiş etiketlerle tuzak modeli

```powershell
python -m kokarca.trap_labels                            # data/labels_reviewed/trap_train.json -> data/yolo/trap_v2
cd tools\weights; python -m kokarca.train one --model yolo11s.pt --data trap_v2 --name tuzak2_yolo11s; cd ..\..
python -m kokarca.trap_compare                           # eski ve yeni model, eşik seçimi, telefon boyutları
```
`train one` aynı adlı modelin üzerine yazar; denemelerde başka bir ad verin. Uygulama eşiği `models/<ad>.json` içindeki `conf` değeridir.

### Ağaç modeli

```powershell
python -m kokarca.stage_data fetch                       # iNaturalist yumurta / nimf fotoğrafları
python -m kokarca.tree_data build                        # data/tree/review.csv kararlarıyla YOLO veri seti
python -m kokarca.tree_train train                       # models/agac_yolo11s.pt (sunucu)
python -m kokarca.tree_train train --name agac_yolo11n   # telefon için küçük model
python -m kokarca.tree_train evaluate                    # outputs/tree_results.json
python -m kokarca.tree_train export                      # models/agac_yolo11n_640.onnx
python -m kokarca.tree_scan video.mp4                    # tek videoyu say
```
Fotoğraflardaki kutular GroundingDINO ile üretildi (`tools/box-venv`, `data/tree/boxes*.json`) ve temas sayfalarından
elle elendi. Kutuları yeniden üretmek yalnızca yeni fotoğraf eklenirse gerekir.

## Testler

```powershell
python -m pytest tests -q
```
48 test vardır. `test_api.py` sunucu uçlarını geçici veritabanıyla, `test_risk.py` risk kurallarını (hiçbir girdi kuralsız kalmamalı), `test_trap_labels.py` düzeltilmiş tuzak etiketlerini ve eşik seçimini, `test_tree_data.py` ağaç veri setini, `test_tree_scan.py` ve `test_dedupe.py`
video sayımını denetler. Ekran görüntülü sonuçlar: `../Test_Raporu/Kokarca_Dedektoru_Test_Raporu.docx`.

## Dürüstlük notları (raporda ve arayüzde de belirtilir)

- Etiketlerin çoğu **otomatik ön-etikettir**. Şu anki mAP değerleri modelin bu ön-etiketlerle uyumunu ölçer.
  Elle düzeltilmiş etiketler geldikçe aynı komutlar gerçek başarıyı verir.
- Görüntülerin çekim tarihi ve konumu yoktur. Tuzak kareleri 01.06–15.10.2025 arasına sırayla yayılmış ve Ordu'daki
  **ORD-01** tuzağına atanmıştır (simüle). Diğer 4 tuzağın sayımları, gerçek hava verisine bağlı **sentetik** bir modelden gelir.
- Düzce ve Sakarya tuzaklarının sayımları da sentetiktir. Batı Karadeniz'de istila yeni olduğu için yoğunluk 2023'ten 2025'e artacak şekilde kurgulanmıştır.
  Bölgenin kuşak takvimi (gerçek hava verisi) ve il bazında iNaturalist gözlemleri **gerçektir**.
- Hava verisi (Open-Meteo), GBIF gözlemleri ve iNaturalist fotoğrafları **gerçektir**. Kaynaklar için `ATTRIBUTION.md`.
- İlk tuzak modelleri otomatik etiketlerle eğitildiği için **karede 2–3 kat fazla sayıyordu** (gerçekte kare başına 6,6 böcek;
  yolo11s 15,5 sayıyordu). Önceki 0,83 mAP, otomatik etiketlerle uyumdu. Eğitim etiketleri düzeltilip `tuzak2_yolo11s` eğitildi:
  aynı 79 test karesinde 6,7 sayıyor, kare başına hata 8,89'dan 0,76'ya indi (`outputs/trap_compare.json`). Emin olunmayan böcekler
  de sayılırsa hata 10,33'ten 1,32'ye iniyor. Eğitim 40 epoch'un 37'sinde durduruldu, 36. epoch'un ağırlığı kullanılıyor.
  Etiketleri yapay zekâ düzeltti; uzman onayı yoktur. Bütün kareler tek tuzaktandır.
- Ağaç modeli internetteki yakın çekim doğa fotoğraflarıyla eğitildi. **Gerçek fındık bahçesi videosunda henüz ölçülmedi.**
  Test bölümündeki 392 fotoğrafta böceği bulma: sunucu modeli %93, telefon modeli %91, tuzak modeli %4 (eşik 0,45; `outputs/tree_results.json`).
- Ağaç taramada tür sınıflandırıcı kapalıdır; doğrulama bölümünde tür doğruluğunu düşürdü.
- Uyarı eşikleri (haftada 10 / 25) örnek değerlerdir. İlaç ve doz için il/ilçe tarım müdürlüğüne danışılmalıdır.

## Klasör yapısı

```
config.yaml            ayarlar (sınıflar, tuzaklar, eşikler, eğitim)
src/kokarca/           tüm Python modülleri
backend/ frontend/     web uygulaması
data/images            standartlaştırılmış görüntüler (ham klasöre dokunulmaz)
data/labels            etkin etiketler (elle > otomatik)
data/labels_manual     Label Studio'dan gelen elle etiketler
data/labelstudio       görevler, etiket arayüzü, Roboflow paketi
data/external          iNaturalist, GBIF, hava verisi
models/                eğitilmiş modeller (.pt + .json)
outputs/               tablolar, şekiller, harita, rapor, sunum
docs/bilgi_tabani      asistanın bilgi tabanı
tools/                 Label Studio, yeniden eğitim ve başlatma betikleri
```
