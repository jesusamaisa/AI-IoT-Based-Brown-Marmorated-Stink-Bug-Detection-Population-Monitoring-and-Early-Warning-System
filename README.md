<div align="center">

# Kokarca Dedektörü

**Fındık bahçelerinde kahverengi kokarca tespiti, sayımı ve erken uyarı sistemi**

*AI-Based Brown Marmorated Stink Bug Detection, Population Monitoring and Early Warning System*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-Ultralytics-111F68)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Android](https://img.shields.io/badge/Android-1.4.0-3DDC84?logo=android&logoColor=white)

<img src="docs/gorseller/web_tespit.jpg" alt="Tuzak fotoğrafında bulunan ve kutulanan kokarcalar" width="85%">

</div>

Kahverengi kokarca (*Halyomorpha halys*) fındığın içini bozan istilacı bir böcektir. Zararı çoğu zaman fındık kırılınca
fark edilir. Bu proje tuzak fotoğrafında ve dal videosunda böceği bulur, sayar ve üreticinin şu sorusuna yanıt arar:
**"Bugün hangi ağaca bakayım?"**

Düzce Üniversitesi Bilgisayar Mühendisliği bitirme projesidir. Düzce ve Sakarya'ya ağırlık verir.

## Aranan böcekler

| Kahverengi kokarca | Yeşil kokarca | Güney yeşil kokarcası |
|:---:|:---:|:---:|
| <img src="docs/gorseller/tur_kahverengi.jpg" width="220" alt="Kahverengi kokarca"> | <img src="docs/gorseller/tur_yesil.jpg" width="220" alt="Yeşil kokarca"> | <img src="docs/gorseller/tur_guney_yesil.jpg" width="220" alt="Güney yeşil kokarcası"> |
| *Halyomorpha halys* | *Palomena prasina* | *Nezara viridula* |

## Neler yapar?

- **Tuzak sayımı:** yapışkan tuzak fotoğrafındaki kokarcaları kutular ve sayar.
- **Ağaç tarama:** dal videosunda kamera hareketini izler, aynı böceği bir kez sayar.
- **Canlı tarama:** kamera görüntüsünde anlık sayım yapar.
- **Risk puanı:** yakalama sayısı, böceğin gelişim dönemi ve sıcaklıktan 0–100 arası puan üretir.
- **Bahçe haritası ve günlük:** hangi ağaçta ne kadar böcek görüldüğünü saklar, öncelikli ağaçları sıralar.
- **Sabit kamera izleme:** kameranın sustuğunu, donduğunu ya da karardığını bildirir.
- **Mücadele asistanı:** soruları kaynak göstererek yanıtlar; ilaç adı ve doz vermez.
- **İnternetsiz Android uygulaması:** sayımı telefonun içinde yapar.

## Web uygulaması

| Bugün | Bahçe haritası |
|:---:|:---:|
| <img src="docs/gorseller/web_bugun.jpg" alt="Bugün sayfası"> | <img src="docs/gorseller/web_bahce.jpg" alt="Bahçe haritası"> |
| **Türler ve zararları** | **Bölgesel risk haritası** |
| <img src="docs/gorseller/web_turler.jpg" alt="Türler ve zararları sayfası"> | <img src="docs/gorseller/web_harita.jpg" alt="Risk haritası"> |

*Ekranlardaki "Örnek bahçe" kayıtları gösterim için üretilmiştir.*

## Android uygulaması

<p align="center"><img src="docs/gorseller/telefon.jpg" alt="Android uygulamasından dört ekran" width="90%"></p>

## Nasıl çalışır?

<p align="center"><img src="docs/gorseller/mimari.png" alt="Sistem mimarisi" width="85%"></p>

Tuzak ile dal için ayrı modeller kullanılır. Tuzakta eğitilen ilk model daldaki böceklerin yalnızca %3,7'sini bulabildi;
dal için eğitilen model %92,9'unu buldu.

## Sonuçlar

| Ölçüm | Sonuç | Neyin üzerinde? |
|---|---|---|
| Tuzakta ortalama sayım hatası | kare başına 8,89 → **0,76** böcek | 79 test karesi |
| Tuzakta kesinlik / duyarlılık | %82 / %83 | 79 test karesi |
| İlk kez görülen böceği bulma | %60 (eğitimde de görünenlerde %85) | 524 test böceği |
| Dalda böceği bulma | %92,9 (telefon modeli %90,7) | 392 doğa fotoğrafı |
| Videoda tekrarsız sayım | 49 böcekten 47'si | 6 **yapay** video |

Hatayı asıl düşüren, modeli büyütmek değil eğitim etiketlerini düzeltmek oldu.

<p align="center"><img src="docs/gorseller/takip.png" alt="Sayma yöntemlerinin ortalama hatası" width="70%"></p>

### Bilinen sınırlar

- Gerçek fındık bahçesinde ve gerçek telefonda deneme yapılmadı; Android sürümü emülatörde sınandı.
- Tuzak testindeki böceklerin %91'i eğitim karelerinde de görünür. Başka bir tuzakta başarı düşebilir.
- Etiketler yapay zekâ aracıyla gözden geçirildi; entomoloji uzmanı onayı yoktur.
- Hava verisi gerçektir. Tuzak tarihleri ve ORD-01 dışındaki tuzakların sayıları benzetimdir.
- Risk puanı ve uyarı sınırları sahada doğrulanmadı. Sistem ilaçlama kararı vermez.

## Kurulum

Gerekenler: Windows 10/11, Python 3.12 ve Node.js 22. NVIDIA ekran kartı isteğe bağlıdır.

```powershell
cd kokarca-tespit
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cu118
pip install -r requirements.txt
npm --prefix frontend install
powershell -ExecutionPolicy Bypass -File tools\start_app.ps1
```

Tarayıcıda <http://localhost:8000> adresini açın. Claude ile yanıt isteğe bağlıdır: `.env.example` dosyasını `.env`
adıyla kopyalayıp anahtarınızı yazın.

**Android:** ONNX modelleri depoda yoktur, ağırlıklardan üretilir:

```powershell
python tools\onnx_hazirla.py
```

Derleme adımları: [mobil/MOBIL.md](mobil/MOBIL.md).

**Testler:**

```powershell
pip install pytest httpx
$env:PYTHONPATH = "src"
python -m pytest tests -q
```

Veri setine ihtiyaç duyan testler, veri yoksa atlanır.

## Klasörler

| Klasör | İçerik |
|---|---|
| [`kokarca-tespit/src/kokarca`](kokarca-tespit/src/kokarca) | Eğitim, tespit, sayım, risk ve ölçüm kodu |
| [`kokarca-tespit/backend`](kokarca-tespit/backend) | FastAPI sunucusu |
| [`kokarca-tespit/frontend`](kokarca-tespit/frontend) | React web arayüzü |
| [`kokarca-tespit/models`](kokarca-tespit/models) | Uygulamanın kullandığı eğitilmiş ağırlıklar |
| [`kokarca-tespit/outputs`](kokarca-tespit/outputs) | Ölçüm sonuçları ve şekiller |
| [`mobil`](mobil) | Capacitor Android uygulaması |

### Depoda olmayanlar

Ham görüntüler, etiketler ve eğitim çıktıları paylaşılmaz. iNaturalist, GBIF ve Open-Meteo verileri
`python -m kokarca.download all` komutuyla yeniden indirilebilir. Tuzak görüntülerinden yalnızca uygulamanın çevrimdışı
gösterimi için birkaç küçültülmüş örnek vardır.

## Hazırlayanlar

- Furkan ALABAŞ
- Muhammed İsa ERKAN

Kod yazımında, etiketlerin gözden geçirilmesinde ve belgelerde yapay zekâ aracı (Claude, Anthropic) kullanılmıştır.

## Kaynaklar ve lisanslar

- Tespit modelleri [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) ile eğitilmiştir (AGPL-3.0).
- Hava verisi [Open-Meteo](https://open-meteo.com), gözlem kayıtları [GBIF](https://www.gbif.org) ve [iNaturalist](https://www.inaturalist.org), harita altlığı © OpenStreetMap katkıcıları.
- Tür fotoğrafları iNaturalist'tendir ve kare biçiminde kırpılmıştır:
  [kahverengi kokarca](https://www.inaturalist.org/observations/239465095) (CC0),
  [yeşil kokarca](https://www.inaturalist.org/observations/27273249) (CC0),
  [güney yeşil kokarcası](https://www.inaturalist.org/observations/250907727) (© jamie bee, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
- Eğitimde kullanılan fotoğrafların atıfları: [ATTRIBUTION.md](kokarca-tespit/ATTRIBUTION.md).
