import type { BugSpec } from './components/Bug'

export type Species = {
  id: string; tr: string; latin: string; group: 'zararli' | 'benzer' | 'faydali'
  status: string; color: string; level: number          // level: fındığa zarar gücü 0–5 (nitel)
  size: string; spec: BugSpec; walk: number
  id_tips: string[]; damage: string; season: string; todo: string
  stats?: { label: string; value: number; max: number; unit?: string; src: string }[]
  facts?: string[]
}

export const SPECIES: Species[] = [
  {
    id: 'halyomorpha_halys', tr: 'Kahverengi kokarca', latin: 'Halyomorpha halys', group: 'zararli',
    status: 'İstilacı · ana zararlı', color: '#c0392b', level: 5, size: '12–17 mm', walk: 0.55,
    spec: { shape: 'shield', body: '#7a5a3f', dark: '#3d2a1c', light: '#c8a77f', pattern: 'marbled', antennaBands: true, edgeChecker: true },
    id_tips: ['Mermer desenli, kahverengi-gri kalkan biçimli gövde', 'Antenlerin son iki segmentinde beyaz bantlar', 'Karın kenarında açık-koyu dama deseni', 'Bacaklarda açık renkli halkalar'],
    damage: 'Fındık iç gelişiminin her döneminde beslenebilir. Erken dönemde boş fındık ve döküm, geç dönemde lekeli, buruşuk ve acı iç oluşturur. Çok sayıda konukçusu olduğu için bahçe kenarındaki bitkilerden sürekli göç eder. Bu yüzden yerli türlerden daha yüksek yoğunluğa ulaşır.',
    season: 'Nisan–Mayıs kışlaktan çıkış · Haziran–Ağustos fındıkta beslenme · Eylül–Ekim evlere, depolara kümelenme',
    todo: 'Feromon tuzağıyla izleyin, kışlayan erginleri toplayıp yok edin, samuray arısı salımlarını destekleyin. İlaçlama kararı için il/ilçe tarım müdürlüğüne danışın.',
    stats: [
      { label: 'Bir sezonda tahmini rekolte kaybı (TZOB)', value: 25, max: 50, unit: '%', src: 'TZOB, Cumhuriyet' },
      { label: 'Mücadele edilmezse zarar (Altınordu Ziraat Odası)', value: 40, max: 50, unit: '%', src: 'Altınordu Ziraat Odası, basın 2025' },
      { label: 'Gürcistan fındık bahçelerinde toplanan kokarcalar içindeki payı (2016)', value: 84, max: 100, unit: '%', src: 'Bosco vd. 2018' },
    ],
    facts: ['Türkiye\'de ilk kez 2017\'de Artvin\'de görüldü.', 'Düzce ve Sakarya bulaşık iller arasında.'],
  },
  {
    id: 'palomena_prasina', tr: 'Yeşil kokarca', latin: 'Palomena prasina', group: 'zararli',
    status: 'Yerli · ana zararlı', color: '#2e7d32', level: 4, size: '12–14 mm', walk: 0.65,
    spec: { shape: 'shield', body: '#4f8a2e', dark: '#24451a', light: '#a9d27a', pattern: 'plain' },
    id_tips: ['Parlak yeşil, ince noktalı yüzey', 'Kanat zarı koyu kahverengi', 'Sonbaharda kahverengimsi renge döner', 'Kahverengi kokarcadan daha küçük ve yuvarlak omuzlu'],
    damage: 'Türkiye\'de lekeli içe en çok neden olan türdür. Samsun\'daki kafes denemelerinde dışı sağlam görünen meyvelerde lekeli iç, boş fındık ve şekilsiz iç zararı bulundu.',
    season: 'Erginler bitki artıkları altında kışlar · Mayıs–Ağustos fındıkta beslenme',
    todo: 'Bahçe temizliği, düzenli gözlem ve resmi mücadele takvimine uyum.',
    stats: [
      { label: 'Lekeli iç (Samsun kafes denemesi)', value: 9.58, max: 15, unit: '%', src: 'Saruhan ve Tuncer 2010' },
      { label: 'Sarıkaramuk (dıştan görülen)', value: 10.42, max: 15, unit: '%', src: 'Saruhan ve Tuncer 2010' },
      { label: 'Boş fındık', value: 6.98, max: 15, unit: '%', src: 'Saruhan ve Tuncer 2010' },
      { label: 'Şekilsiz iç', value: 3.01, max: 15, unit: '%', src: 'Saruhan ve Tuncer 2010' },
      { label: '15 ilde 3 yıl ortalama lekeli iç', value: 7.44, max: 15, unit: '%', src: 'DergiPark derlemesi' },
    ],
  },
  {
    id: 'gonocerus_acuteangulatus', tr: 'Kenar böceği', latin: 'Gonocerus acuteangulatus', group: 'zararli',
    status: 'Yerli · fındık zararlısı', color: '#e67e22', level: 3, size: '11–14 mm', walk: 0.5,
    spec: { shape: 'long', body: '#9a5a2e', dark: '#4a2614', light: '#d49a64', pattern: 'plain', thickAntenna: true },
    id_tips: ['İnce uzun, kırmızımsı kahverengi gövde', 'Sivri çıkıntılı omuzlar', 'Kalın antenler, son segment koyu', 'Kalkan biçimli değil: Coreidae ailesinden'],
    damage: 'Yeşil kokarcayla birlikte fındık bahçelerinde sık görülür. İç fındıkta benzer lekelenme ve boşluk yapar. Türkiye için türe özgü ayrı bir zarar oranı bulunamadı.',
    season: 'Haziran–Eylül fındıkta beslenme',
    todo: 'Kokarcalarla aynı izleme ve mücadele programı içinde değerlendirilir.',
  },
  {
    id: 'nezara_viridula', tr: 'Güney yeşil kokarcası', latin: 'Nezara viridula', group: 'zararli',
    status: 'Kozmopolit · ikincil', color: '#16a085', level: 2, size: '13–16 mm', walk: 0.6,
    spec: { shape: 'slim', body: '#5aa13a', dark: '#2a5a1c', light: '#b6e08a', pattern: 'dots' },
    id_tips: ['Yeşil, kenarları düz ve uzunca gövde', 'Skutellum önünde 3 küçük beyaz nokta', 'Kanat zarı saydamımsı'],
    damage: 'Sebze ve baklagillerde yaygındır. Fındıkta ikincil öneme sahiptir. Yeşil kokarcayla karıştırıldığı için tür ayrımı önemlidir.',
    season: 'Haziran–Ekim, sıcak yıllarda daha bol',
    todo: 'Fındıkta tek başına mücadele gerektirmez; izlemede sayılır.',
  },
  {
    id: 'rhaphigaster_nebulosa', tr: 'Gri kokarca (benzer tür)', latin: 'Rhaphigaster nebulosa', group: 'benzer',
    status: 'Yerli · zararsız benzer', color: '#7f8c8d', level: 1, size: '14–16 mm', walk: 0.7,
    spec: { shape: 'shield', body: '#8f8576', dark: '#3e3830', light: '#d8d0c2', pattern: 'speckled', edgeChecker: true },
    id_tips: ['Gri-kahverengi, ince siyah noktacıklı', 'Karın altında öne uzanan belirgin diken (H. halys\'te yok)', 'Kahverengi kokarcayla en sık karışan tür'],
    damage: 'Evlere girer ama fındıkta önemli bir zarar yapmaz. Yanlış teşhis gereksiz ilaçlamaya yol açabilir. Bu yüzden projedeki tür sınıflandırıcısı bu türü ayrıca öğrenir.',
    season: 'Sonbaharda evlere girer',
    todo: 'İlaçlamaya gerek yoktur. Doğru teşhis yeterlidir.',
  },
  {
    id: 'trissolcus_japonicus', tr: 'Samuray arısı', latin: 'Trissolcus japonicus', group: 'faydali',
    status: 'Faydalı · yumurta parazitoiti', color: '#2c3e50', level: 0, size: '1–2 mm', walk: 0.5,
    spec: { shape: 'wasp', body: '#1d1d1f', dark: '#111', light: '#9aa' },
    id_tips: ['Çok küçük, parlak siyah arı', 'Dirsekli antenler', 'Sokmaz, insana zararsızdır'],
    damage: 'Kahverengi kokarcanın yumurtalarına yumurta bırakır. Çıkan larva yumurtanın içini yer ve kokarca yavrusu çıkmaz. Düzce\'deki fındık bahçelerinde kokarca yumurtalarının samuray arısıyla parazitlendiği görüldü.',
    season: 'Haziran–Ağustos, kokarca yumurta döneminde',
    todo: 'Salım yapılan bahçelerde geniş etkili ilaçlardan kaçının.',
    facts: ['Bakanlık 2026\'da 40 ilde salım planladı.'],
  },
  {
    id: 'coccinella_septempunctata', tr: 'Uğur böceği', latin: 'Coccinella septempunctata', group: 'faydali',
    status: 'Faydalı · avcı', color: '#c0392b', level: 0, size: '5–8 mm', walk: 0.45,
    spec: { shape: 'round', body: '#d63a2f', dark: '#3a0f0b', light: '#ff8a7a', pattern: 'spots7' },
    id_tips: ['Kırmızı, 7 siyah benekli yuvarlak gövde', 'Tuzakta yakalanabilir'],
    damage: 'Fındığa zarar vermez; yaprak bitlerini yiyerek bahçeye yarar sağlar.',
    season: 'İlkbahar–yaz',
    todo: 'Öldürmeyin. Tuzakta çok yakalanıyorsa tuzak yerini değiştirin.',
  },
]

export const GROUPS = { zararli: 'Zararlı', benzer: 'Zararsız benzer', faydali: 'Faydalı' }

export const SOURCES = [
  { t: 'Saruhan, İ. ve Tuncer, C. (2010). Samsun\'da Palomena prasina\'nın fındıkta zararı. Anadolu Tarım Bilimleri Dergisi 25(2).', u: 'https://dergipark.org.tr/download/article-file/236483' },
  { t: 'Palomena prasina\'nın Türkiye fındık bahçelerinde ekonomik zarar seviyeleri (TR Dizin)', u: 'https://search.trdizin.gov.tr/yayin/detay/1171599' },
  { t: 'Bosco vd. (2018). Halyomorpha halys, a serious threat for hazelnut in newly invaded areas. J. Pest Science', u: 'https://iris.unito.it/handle/2318/1664159' },
  { t: 'Fındık Araştırma Enstitüsü: Kahverengi Kokarca ve Mücadelesi', u: 'https://arastirma.tarimorman.gov.tr/findik/Belgeler/Kahverengi%20Kokarca%20-%20K%C3%B6keni%20Biyolojisi%20Zararlar%C4%B1%20ve%20M%C3%BCcadelesi.docx' },
  { t: 'Cumhuriyet: Fındıkta üçlü zarar', u: 'https://www.cumhuriyet.com.tr/turkiye/findikta-uclu-zarar-250-bin-ton-kayip-2446781' },
  { t: 'NTV: Kahverengi kokarca ile mücadele sürüyor', u: 'https://www.ntv.com.tr/turkiye/kahverengi-kokarca-ile-mucadele-suruyor,PVU59j_4xU6ke02q63rjfw' },
  { t: 'Gazete Birlik: Düzce\'de samuray arısı', u: 'https://www.gazetebirlik.com/yerel-haberler/duzcede-samuray-aricigi-findik-bahcelerinde-kahverengi-kokarca-ile-mucadelenin-yuzunu-gulduruyor/1056137' },
]
