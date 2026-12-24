# Kokarca Dedektörü – Mobil uygulama (Android, iOS)

Bu klasör, `../kokarca-tespit/frontend` web arayüzünün **Capacitor** ile sarılmış mobil sürümüdür.
Ekranlar, CSS, animasyonlar ve grafikler web sürümüyle aynıdır. Asıl `frontend/` klasörüne dokunulmadı.
Web sürümü olduğu gibi çalışmaya devam eder.

Hazır APK: **`Kokarca_Dedektoru_1.4.0.apk`** (64 bit telefonlar, 130 MB) ve `Kokarca_Dedektoru_1.4.0_eski_telefon_32bit.apk` (eski telefonlar). Hata ayıklama imzalıdır, telefona doğrudan kurulabilir.

## 1.4.0 sürümünde eklenenler

- **Canlı tarama:** kamera görüntüsünde anlık sayım, yakınlaşma, titreşim, sesli sayı, pil tasarrufu.
- **Yerel model:** telefonda ONNX Runtime (Android). Açılamazsa tarayıcı içi WASM kullanılır.
  Emülatörde 38 saniyelik videonun taranması 267 saniyeden 86 saniyeye indi; gerçek telefonda ölçülmedi.
- **Hesap ve eşitleme (isteğe bağlı), uzman görüşü, kameralar, haftalık rapor, İngilizce, sesli asistan.**
- ONNX Runtime'ın kullanım verisi gönderimi kapatıldı.

## 1.3.0 sürümünde eklenenler

- **Bugün sayfası:** risk puanı, böceğin evresi ve bakılması gereken ağaçlar.
- **Bahçe günlüğü:** tuzak kontrolü, mücadele ve gözlem kayıtları; mücadele öncesi ve sonrası karşılaştırması.
- **Bahçe raporu:** yazdırma ya da PDF, Excel (CSV) ve Android paylaşma penceresi.
- **Yedek:** bahçeler ve günlük JSON dosyasına alınır; web ve telefon aynı dosyayı açar.
- **Çekim kalitesi uyarısı, geçmiş, uygulama içi kılavuz.**
- **Telefon alışkanlıkları:** ilk açılış tanıtımı, alt menü, çekip yenileme, simge kısayolları, sonucu paylaşma,
  açık/koyu tema, büyük yazı, titreşim, silineni geri alma.

## İki çalışma modu

| | Sunucu modu | Çevrimdışı mod |
|---|---|---|
| Ne zaman | Ayarlar'a sunucu adresi yazılır ve sunucuya ulaşılırsa | Adres boşsa, sunucuya ulaşılamazsa ya da "her zaman çevrimdışı" seçilirse |
| Tespit | Sunucudaki yeni tuzak modeli (tuzak2_yolo11s) + tür sınıflandırıcı + SAHI + EigenCAM | Telefonda ONNX (ONNX Runtime Android; yedek: WASM, 640 px): hassas yeni model ya da hızlı küçük model (YOLO11n) |
| Tuzak, risk, bölge, sonuçlar | Canlı API | Uygulamaya gömülü anlık görüntü (`public/offline/`) |
| Risk simülatörü | Bulanık sistem sunucuda | Önceden hesaplanmış ızgaradan ara değerleme (fark en çok ~3 puan) |
| Mücadele asistanı | Claude (anahtar sunucudaki `.env`'de) | Bilgi tabanı araması (TF-IDF, telefonda) |
| Kokarca bildir | Sunucu veritabanına | Telefonda saklanır |
| **Ağaç tara** | Sunucuda YOLO11s ağaç modeli, saniyede 5 kare, en çok 120 sn | Telefonda YOLO11n ağaç modeli, saniyede 3 kare, ilk 60 sn |
| **Bahçe haritası** | Kayıtlar her iki modda da **telefonda** tutulur | Aynı |
| **Risk uyarısı** | Sunucudaki uyarılar + bahçe yoğunluğu | Yalnızca telefondaki bahçe kayıtlarının yoğunluğu |

Üst çubuktaki rozet (**Sunucu** / **Çevrimdışı**) hangi modda olunduğunu gösterir. Uygulamanın içinde hiçbir API anahtarı yoktur.

### Bilgisayarı sunucu yapmak (aynı Wi-Fi)
```powershell
cd "..\kokarca-tespit"
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
```
`ipconfig` ile bilgisayarın IPv4 adresini bulun. Uygulamada **Ayarlar → Sunucu adresi** alanına `http://192.168.x.x:8000` yazın.
Windows güvenlik duvarı sorarsa "Özel ağlar" için izin verin. Arka uç CORS ayarına mobil kaynak (`http://localhost`) eklendi.

## Bildirimler

**Ayarlar → Bildirimler** bölümünden açılır; ilk açılışta Android izin sorar. Firebase hesabı gerekmez.
- **Risk yükselince bildir:** uygulama açılınca ve öne gelince uyarılara bakılır. Uygulama kapalıyken `public/runners/risk.js`
  6 saatte bir sunucunun `/api/alerts` adresini yoklar. Bunun için sunucu adresi yazılmış ve sunucu ulaşılır olmalıdır.
  Android pil tasarrufu nedeniyle bu kontrolü geciktirebilir; acil uyarı kanalı olarak düşünülmemelidir.
- **Her pazar 09.00'da tarama hatırlat:** telefonun kendi takvimiyle çalışır, internet istemez.

## Klasör yapısı
```
mobil/
├─ src/                      web arayüzünün kopyası + mobil eklemeler
│  ├─ platform.ts            mod (sunucu/çevrimdışı), sunucu adresi, ayarlar
│  ├─ api.ts                 her çağrı: sunucu → olmazsa gömülü veri
│  ├─ offline/detector.ts    cihazda YOLO11n (letterbox, NMS, kutu çizimi, uyarı düzeyi)
│  ├─ offline/treeScan.ts    cihazda ağaç tarama: kamera hareketi + tekrar saymayan sayaç
│  ├─ offline/orchard.ts     bahçe kayıtları ve yoğunluk uyarıları (telefonda)
│  ├─ notify.ts              bildirim izinleri, haftalık hatırlatma
│  ├─ offline/rag.ts         cihazda bilgi tabanı araması
│  ├─ offline/data.ts        gömülü JSON, bulanık ızgara, yerel bildirimler
│  ├─ lib/                   öncelik listesi, çekim kalitesi, geçmiş, dışa aktarma, paylaşma, tercihler
│  ├─ pages/                 sayfalar (Bugün, Günlük, Rapor, Ayarlar ...)
│  └─ mobile.css             üst çubuk, açılır menü, 375 px düzeni
├─ public/offline/           tools/snapshot.py çıktısı (JSON, şekiller, örnek görseller)
├─ public/models/            tuzak2_yolo11s_640.onnx (hassas), yolo11n_all_640.onnx (hızlı), agac_yolo11n_640.onnx (ağaç)
├─ public/runners/risk.js    uygulama kapalıyken risk kontrolü
├─ tools/snapshot.py         ana projeden çevrimdışı veriyi yeniden üretir (ana projeyi değiştirmez)
├─ tools/make_icons.py       logodan Android simgesi ve açılış ekranı
├─ capacitor.config.json
└─ android/                  Android Studio projesi
```

## Yeniden derleme

Gerekenler: Node 22+, Android Studio (SDK 36), **JDK 21**. Android Studio'nun kendi JDK'sı 25'tir; bu Gradle sürümü onu desteklemez.
Aşağıdaki yolu kendi JDK 21 klasörünüzle değiştirin.

```powershell
cd mobil
npm install
python tools\snapshot.py          # ana projedeki sonuçlar değiştiyse (isteğe bağlı); yalnızca modeller için --hizli
npm run build
npx cap sync android
cd android
$env:JAVA_HOME = "C:\yol\jdk-21"
.\gradlew.bat assembleDebug
# çıktı: android\app\build\outputs\apk\debug\app-arm64-v8a-debug.apk (ve öteki işlemci türleri)
```
Android Studio ile: `npx cap open android`, ardından **Settings → Build Tools → Gradle → Gradle JDK = 21** ve **Run ▶**.

Notlar:
- Capacitor 9'un CLI'ı Node 24 istediği için **Capacitor 8** kullanıldı.
- TypeScript 7 `.ts` yapılandırmayı okuyamadığı için yapılandırma `capacitor.config.json` dosyasında.

### Mağaza (Play Store) sürümü
Mağaza için imzalı **release** derlemesi gerekir (`gradlew bundleRelease` + kendi imza anahtarınız).
İmza anahtarı oluşturmak ve mağazaya yüklemek sizin onayınız ve hesabınızla yapılmalıdır. Bu adımlar yapılmadı.

## iOS
iOS derlemesi **macOS + Xcode** gerektirir; Windows'ta yapılamaz. Mac'te:
```bash
npm install @capacitor/ios@8
npx cap add ios
npx cap sync ios
npx cap open ios      # Xcode'da imzalama ekibini seçip ▶
```
`ios/App/App/Info.plist` dosyasına Türkçe izin metinleri ekleyin:
```xml
<key>NSCameraUsageDescription</key>
<string>Tuzak ve böcek fotoğrafı çekip kokarca tespiti yapmak için kamera kullanılır.</string>
<key>NSPhotoLibraryUsageDescription</key>
<string>Galerideki tuzak fotoğraflarını analiz etmek için fotoğraflarınıza erişilir.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Kokarca gördüğünüz yeri haritada işaretlemek için konumunuz kullanılır.</string>
```
Sunucuya `http://` ile bağlanmak için `NSAppTransportSecurity → NSAllowsLocalNetworking = YES` gerekir.

## Bilinen sınırlar
- Çevrimdışı modda tür sınıflandırıcı, SAHI ve EigenCAM yoktur (PyTorch gerektirir); 79 düzeltilmiş test karesinde
  kare başına sayım hatası: hassas model 0,85, hızlı model 1,94, sunucudaki model 0,76.
- Ağaç modeli internetteki yakın çekim fotoğraflarla eğitildi; gerçek fındık bahçesi videosunda henüz ölçülmedi.
  Telefondaki model test fotoğraflarındaki böceklerin %91, sunucudaki %93 kadarını buluyor.
  Telefonda tarama video süresinden uzun sürer, ekran açık kalmalıdır.
- Harita altlığı (OpenStreetMap) internet ister; çevrimdışıyken noktalar boş zemin üzerinde görünür.
- Çevrimdışı veriler, `tools/snapshot.py` çalıştırıldığı andaki sonuçlardır.
- Raporda belirtilen sınırlar (otomatik ön-etiketler, simüle tuzaklar) mobil sürüm için de geçerlidir.
