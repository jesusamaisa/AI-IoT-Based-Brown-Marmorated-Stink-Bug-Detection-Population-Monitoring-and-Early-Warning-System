/** "Nasıl kullanılır" sayfasının içeriği. app: yalnızca telefon uygulamasında, web: yalnızca web sürümünde görünür. */
export type Step = { t: string; app?: boolean; web?: boolean }
export type Topic = { id: string; icon: string; title: string; to?: string; lead: string; steps: Step[]; tip?: string }
export const TOPICS: Topic[] = [
  { id: 'baslangic', icon: '🌱', title: 'İlk kurulum', to: '/bahce', lead: 'Bahçenizi bir kez tanıtın, sonra her şey ona kaydedilir.', steps: [
    { t: 'Bahçe haritası sayfasını açın ve bahçeye bir ad verin.' }, { t: 'Sıra sayısını ve bir sıradaki ağaç sayısını yazıp Bahçeyi oluştur\'a basın.' },
    { t: 'Bugün sayfasında size en yakın yeri seçin. Mevsim bilgisi buna göre gelir.' }, { t: 'Ayarlar\'da haftalık tarama hatırlatmasını açın.', app: true }] },
  { id: 'bugun', icon: '🏠', title: 'Bugün hangi ağaca bakmalıyım?', to: '/', lead: 'Bugün sayfası, kayıtlarınıza göre öncelikli ağaçları sıralar.', steps: [
    { t: 'Listedeki ağacın yanındaki Tara düğmesine basın; ağaç numarası kendiliğinden dolar.' }, { t: 'Risk puanı için son 7 günün tuzak sayısını günlüğe yazın.' },
    { t: 'Puan 60 ve üzeriyse yüksek, 35–60 arası orta, altı düşüktür.' }], tip: 'Risk puanı tuzak sayısından, böceğin evresinden ve o dönemin olağan sıcaklığından hesaplanır.' },
  { id: 'tespit', icon: '🔍', title: 'Tuzak fotoğrafındaki kokarcaları saymak', to: '/tespit', lead: 'Yapışkan tuzağın fotoğrafındaki böcekleri sayar.', steps: [
    { t: 'Fotoğraf çek\'e basın ya da galeriden seçin.', app: true }, { t: 'Fotoğrafı kutuya sürükleyin ya da tıklayıp seçin.', web: true },
    { t: 'Tuzağın tamamı kareye girsin, telefon yüzeye dik dursun.' }, { t: 'Turuncu kutular kahverengi kokarcadır. Sayı ve öneri sonuçla birlikte çıkar.' },
    { t: 'Çok fazla yanlış kutu varsa Güven eşiği\'ni artırıp Yeniden çalıştır\'a basın.' }, { t: 'Sonucu paylaş ile kutulu görseli gönderin.' }] },
  { id: 'agac', icon: '🌳', title: 'Ağaç taramak', to: '/agac-tara', lead: 'Dal videosunda aynı böceği bir kez sayar.', steps: [
    { t: 'Dala 30–60 cm yaklaşın, 10–60 saniye yavaşça gezin.' }, { t: 'Yaprak altlarını ve çotanakları gösterin.' }, { t: 'Yanlış bulunan böceği Sayma düğmesiyle çıkarın.' },
    { t: 'Bahçeyi, sırayı ve ağacı seçip Kaydet\'e basın.' }], tip: 'Bulanık, karanlık ya da uzaktan çekimde uyarı çıkar. Uyarı çıktıysa yeniden çekin: ölçümde küçük görünen böceklerin yarısından fazlası bulunamadı.' },
  { id: 'canli', icon: '📹', title: 'Canlı tarama', to: '/canli', lead: 'Video çekip beklemeden, kamerayı gezdirirken sayın.', steps: [
    { t: 'Kamerayı başlat\'a basın ve izin verin.' }, { t: 'Dala 30–60 cm yaklaşıp yavaşça gezdirin. Her kokarca bir kez sayılır, sayı sesli söylenir.' }, { t: 'Telefon böcek bulunca titrer.', app: true },
    { t: 'Böceğe dokununca köşedeki pencere ona yakınlaşır. Görüntü netken fotoğraf kendiliğinden çekilir.' }, { t: 'Bitir ve kaydet\'e basıp sonucu ağaca kaydedin.' }],
    tip: 'Pil tasarrufu küçük modeli kullanır ama uzaktaki böcekleri daha çok kaçırır: ölçümde uzaktan çekilmiş böceklerin büyük model %73\'ünü, en küçük model %47\'sini buldu.' },
  { id: 'uzman', icon: '👨‍🔬', title: 'Türden emin değilseniz', to: '/uzman', lead: 'Model emin olmadığında tür adı söylemez, “türü belirsiz” der.', steps: [
    { t: 'Ağaç tara sonucunda böceğin altındaki Uzmana sor\'a basın.' }, { t: 'Cevap Uzman görüşü sayfasında görünür. Sunucuda uzman hesabı tanımlı olmalıdır.' }] },
  { id: 'haftalik', icon: '📨', title: 'Haftalık rapor', to: '/haftalik', lead: 'Son 7 günü önceki haftayla karşılaştırır.', steps: [
    { t: 'Yazdır ya da Paylaş ile gönderin.' }, { t: 'Ayarlar\'da her pazar bildirim gelmesini açın.', app: true }] },
  { id: 'bahce', icon: '🧭', title: 'Bahçe haritasını okumak', to: '/bahce', lead: 'Her kare bir ağaçtır, üstündeki sayı son taramadır.', steps: [
    { t: 'Koyu kareler kokarcanın yoğun olduğu ağaçlardır; boş kareler taranmamıştır.' }, { t: 'Bir kareye dokunun: ağacın geçmişi ve grafiği açılır.' },
    { t: 'Elle saydıysanız Elle sayım kutusuna yazıp Ekle\'ye basın.' }, { t: 'Bahçe raporu düğmesiyle Excel dosyası ya da yazdırılabilir rapor alın.' }] },
  { id: 'gunluk', icon: '📒', title: 'Günlük tutmak', to: '/gunluk', lead: 'Ne yaptığınızı yazın, işe yarayıp yaramadığını grafikte izleyin.', steps: [
    { t: 'Tuzak kontrolünde yalnızca son kontrolden beri gelen yeni kokarcaları yazın.' }, { t: 'Mücadele gününü yazın ve sonraki 3 hafta içinde aynı ağaçları yeniden tarayın.' },
    { t: 'Grafikteki yeşil çizgi mücadele gününü, altındaki satır önceki ve sonraki ortalamayı gösterir.' }] },
  { id: 'yedek', icon: '💾', title: 'Yedek almak', to: '/ayarlar', lead: 'Kayıtlarınız kaybolmasın.', steps: [
    { t: 'Ayarlar sayfasında Yedek al\'a basın ve dosyayı kaydedin.' }, { t: 'Yeni telefonda Yedekten yükle ile aynı dosyayı seçin.' }, { t: 'Web sürümü ile telefonun yedekleri birbirinde açılır.' }] },
  { id: 'esitleme', icon: '☁️', title: 'Telefon ile bilgisayarı eşitlemek', to: '/ayarlar', lead: 'Bahçeler telefonda ve bilgisayarda aynı olsun.', steps: [
    { t: 'Ayarlar\'da sunucuya bağlanıp Eşitleme\'yi açın. İki taraftaki kayıtlar birleşir, silinenler de silinir.', app: true }, { t: 'Aynı bilgisayarı birkaç kişi kullanıyorsa Ayarlar\'dan hesap açın; herkes yalnızca kendi bahçesini görür.' }] },
  { id: 'kamera', icon: '📡', title: 'Sabit kamera', to: '/kameralar', lead: 'Kameranın çalışıp çalışmadığını görün.', steps: [
    { t: 'Kameranın bağlı olduğu bilgisayarda Kameralar sayfasındaki komutu çalıştırın.' }, { t: 'Kamera susarsa, donarsa, kararırsa ya da merceği kapanırsa durum değişir.' }] },
  { id: 'baglanti', icon: '📶', title: 'İnternetsiz kullanmak', to: '/ayarlar', lead: 'Bahçede internet yoksa da çalışır.', steps: [
    { t: 'Üstteki rozet Çevrimdışı ise tespit telefonun içinde yapılır.', app: true }, { t: 'Bilgisayarınızdaki sunucuya bağlanmak için adresini Ayarlar\'a yazın. Daha büyük model ve asistan açılır.', app: true },
    { t: 'Web sürümü bilgisayardaki sunucuya bağlıdır. Bahçede internetsiz kullanmak için Android uygulamasını kurun.', web: true }] },
]
export const FAQ: { q: string; a: string }[] = [
  { q: '"0 kokarca" çıktı, bahçem temiz mi?', a: 'Hayır, bu kesin değildir. Yaprak arkasındaki böcek görünmez. Birkaç ağacı farklı yönlerden tarayın ve tuzakları kontrol edin.' },
  { q: 'Böcek var ama bulamadı.', a: 'Biraz daha yaklaşın, gölgede ve sabit çekin. Güven eşiğini azaltmak da daha çok böcek buldurur ama yanlış kutu sayısını artırır.' },
  { q: 'Türü yanlış söyledi.', a: 'Kahverengi kokarcaya benzeyen zararsız türler vardır. Türler sayfasındaki beyaz antenli ayrımına bakın; emin değilseniz fotoğrafı tarım müdürlüğüne gösterin.' },
  { q: 'Hangi ilacı kullanmalıyım?', a: 'Uygulama ilaç ve doz önermez. İl ya da ilçe tarım müdürlüğüne danışın.' },
  { q: 'Tuzak izleme sayfasındaki sayılar gerçek mi?', a: 'Hava verisi gerçektir. ORD-01 tuzağının sayıları gerçek fotoğraflardan çıkarıldı ama tarihleri benzetimdir; öteki tuzakların sayıları yapaydır ve sayfada böyle yazar.' },
  { q: 'Fotoğraflarım bir yere gidiyor mu?', a: 'Fotoğraf yalnızca sayım için işlenir ve saklanmaz. Telefon uygulaması çevrimdışıyken fotoğraf telefondan çıkmaz.' },
]
