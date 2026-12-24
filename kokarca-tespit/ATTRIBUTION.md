# Veri kaynakları ve lisanslar

| Kaynak | Ne için | Lisans / koşul |
|---|---|---|
| Proje görüntüleri (`../Proje Kokarca Böceği`) | Tespit modeli: tuzak kamerası (gece/gündüz), yakın çekim, internet | Proje sahibine ait. Filigranlı/telif yazılı internet görselleri (`data/meta/excluded.csv`) kullanılmadı. |
| iNaturalist araştırma düzeyi gözlem fotoğrafları (`data/external/inat/`) | Tür sınıflandırıcı | Her fotoğrafın kendi CC lisansı (CC0, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA) ve sahibi `docs/atif/inat_turler.csv` içinde. Yalnızca ticari olmayan, akademik kullanım içindir. Fotoğraflar yeniden dağıtılmaz; yalnızca depo README'sindeki üç tür fotoğrafı (CC0, CC BY) istisnadır ve atıfları oradadır. |
| iNaturalist yumurta ve nimf fotoğrafları (`data/external/inat_stage/`) | Ağaç modeli | Her fotoğrafın CC lisansı ve sahibi `docs/atif/inat_yumurta_yavru.csv` içinde. Ağaç modeli `inat/` fotoğraflarını da kullanır. Fotoğraflar yeniden dağıtılmaz. |
| Mele ve ark. 2025, “X-ray images of hazelnut kernels”, Mendeley Data, doi:10.17632/3wvvr7rz57.1 (`data/external/hazelnut_xray/`) | Fındık içi hasarı ön denemesi | CC BY 4.0. Fındık başına 40 kesit, 256 piksele küçültülmüş. |
| GroundingDINO-tiny (IDEA-Research) | Doğa fotoğraflarında kutu önerisi | Apache-2.0. |
| iNaturalist bölge gözlemleri (`data/external/region_observations.csv`) | Düzce & Sakarya sayfası, harita | Gözlem başına bağlantı dosyada; yalnız tür, konum, tarih saklanır (gözlemci adı saklanmaz, fotoğraf indirilmez). |
| GBIF.org gözlem kayıtları (`data/external/gbif_occurrences.csv`) | Risk haritası | GBIF kullanım koşulları; kayıtların çoğu CC BY / CC0. Atıf: GBIF.org (erişim 2026), Occurrence Search, Halyomorpha halys, Palomena prasina, Nezara viridula; TR, GE, BG, GR. |
| Open-Meteo Historical Weather API (`data/external/weather/`) | Gün-derece, risk, tahmin | CC BY 4.0, “Weather data by Open-Meteo.com”. |
| OpenStreetMap harita altlığı (web uygulaması) | Harita | © OpenStreetMap katkıcıları, ODbL. |
| Ultralytics YOLO11/YOLOv8/RT-DETR ön-eğitimli ağırlıklar | Transfer öğrenme | AGPL-3.0. |

Bilgi tabanı (`docs/bilgi_tabani/`), Fındık Araştırma Enstitüsü ve Tarım ve Orman Bakanlığı yayınlarından **özetlenerek**
Türkçe yeniden yazılmıştır. Her dosyanın başında kaynak belirtilmiştir.
