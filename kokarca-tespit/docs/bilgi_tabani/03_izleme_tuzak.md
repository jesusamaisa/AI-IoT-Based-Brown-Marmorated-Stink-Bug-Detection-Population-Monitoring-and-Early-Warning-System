---
baslik: Tuzakla izleme ve erken uyarı
kaynak: Fındık Araştırma Enstitüsü; Kargar vd. 2024 (edge cihazda H. halys tespiti); bu projenin sistem tasarımı
---
# Feromon tuzakları
Kahverengi kokarca için kümelenme (agregasyon) feromonu içeren tuzaklar kullanılır. Tuzaklar izleme amaçlıdır. Bahçe kenarına, çit ve orman sınırına yakın, 1,5–2 m yüksekliğe asılır. Tuzaklar haftada en az bir kez kontrol edilmeli, yakalanan böcekler sayılıp kaydedilmeli, yapışkan yüzey düzenli yenilenmelidir.

# Otomatik sayım (bu proje)
Bu projede tuzağa bakan sabit bir kamera gece ve gündüz fotoğraf çeker. Yapay zekâ modeli (YOLO) her fotoğraftaki kokarcaları bulur ve sayar. Böylece elle sayım gerekmez ve sayılar zaman serisi olarak izlenir. Tuzak yapışkan olduğu için sayım birikimlidir. Yeni yakalanan böcek sayısı, ardışık günler arasındaki artıştan hesaplanır.

# Uyarı eşikleri
Projede kullanılan varsayılan eşikler tuzak başına haftalık yeni yakalanan kahverengi kokarca sayısına göredir:
- 10 ve üzeri: **dikkat**. Tuzak kontrolünü sıklaştırın, bahçe kenarlarını gözleyin.
- 25 ve üzeri: **eylem**. İl/ilçe tarım müdürlüğüne bilgi verin, mücadele kararı için uzman görüşü alın.

Bu eşikler örnek değerlerdir. Resmi eşik ve ilaçlama zamanı için Tarım ve Orman Bakanlığı ile Fındık Araştırma Enstitüsü duyuruları esas alınmalıdır.

# Bulanık mantık risk skoru
Sistem üç girdiyi birleştirerek 0–100 arası bir risk skoru üretir: son 7 gündeki yakalama, birikmiş gün-derece (kuşak) ve son 7 günün ortalama sıcaklığı. 60 ve üzeri yüksek, 35–60 orta, altı düşük kabul edilir.
