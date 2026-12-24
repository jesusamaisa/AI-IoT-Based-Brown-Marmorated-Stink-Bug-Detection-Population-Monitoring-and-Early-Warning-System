/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip as LTooltip } from 'react-leaflet'
import { api, RISK_COLORS, type Trap } from '../api'

const fmt = (d: string) => new Date(d).toLocaleDateString('tr-TR', { day: '2-digit', month: 'short' })
const PROV_COL: Record<string, string> = { Sakarya: '#1565c0', Kocaeli: '#90caf9', 'Düzce': '#7b1fa2', Zonguldak: '#8d6e63', 'Bartın': '#bcaaa4', Bolu: '#9ccc65' }
const SP_SHORT: Record<string, string> = { 'Halyomorpha halys': 'Kahverengi kokarca', 'Palomena prasina': 'Yeşil kokarca', 'Nezara viridula': 'Güney yeşil kokarcası' }
const TRAP_COL: Record<string, string> = { 'DUZ-01': '#7b1fa2', 'DUZ-02': '#ab47bc', 'DUZ-03': '#ce93d8', 'SAK-01': '#1565c0', 'SAK-02': '#42a5f5', 'SAK-03': '#90caf9' }

const SOURCES = [
  { t: 'Bakanlık: Düzce ve Sakarya bulaşık iller arasında (KTAE, BGT 2025-1)', u: 'https://arastirma.tarimorman.gov.tr/ktae/Belgeler/BGT/bgt_2025_1_Halyomorpha_halys_ve_Mucadelesi.pdf' },
  { t: 'Düzce İl Tarım ve Orman Müdürlüğü: "Gördüğünüz yerde yok edin" çağrısı', u: 'https://www.haberturk.com/duzce-haberleri/115381315-tarim-ve-orman-il-mudurlugunden-kahverengi-kokarca-cagrisigordugunuz-yerde-yok-et' },
  { t: 'Düzce: samuray arısı fındık bahçelerinde kokarca yumurtalarını parazitliyor', u: 'https://www.gazetebirlik.com/yerel-haberler/duzcede-samuray-aricigi-findik-bahcelerinde-kahverengi-kokarca-ile-mucadelenin-yuzunu-gulduruyor/1056137' },
  { t: 'Düzce\'de kahverengi kokarcaya karşı kış mücadelesi', u: 'https://www.yenicaggazetesi.com/duzcede-kahverengi-kokarcaya-karsi-harekete-gecildi-1080607h.htm' },
  { t: 'Sakarya Büyükşehir: çiftçilere feromon tuzağı dağıtımı', u: 'https://sakarya.bel.tr/1/Haber/sakaryada-kahverengi-kokarca-kabusuyla-mucadele-basladi-buyuksehir-ekibi-sahada-ciftcilere-feromon-tuzagi-ulastiriyor/24540' },
  { t: 'Sakarya: yerli feromon tuzağı geliştirildi', u: 'https://www.sakarya.bel.tr/tr/Haber/kahverengi-kokarca-zararlisi-icin-onemli-adim/24133' },
  { t: 'Özdemir (SUBÜ): Sakarya\'da yerli yumurta parazitoitleri; Düzce ve Bartın\'da tespit', u: 'https://dergipark.org.tr/tr/download/article-file/3088149' },
]

export default function Region() {
  const [d, setD] = useState<any>(null)
  const [traps, setTraps] = useState<Trap[]>([])
  const [dates, setDates] = useState<string[]>([])
  const [idx, setIdx] = useState(0)
  const [err, setErr] = useState('')
  useEffect(() => {
    api.region().then(setD).catch(e => setErr(String(e.message)))
    api.traps().then(r => {
      const ds = r.dates.filter(x => x >= '2025-06-01')
      setDates(ds); setIdx(Math.max(0, ds.indexOf('2025-07-10')))
    })
  }, [])
  const date = dates[idx]
  useEffect(() => { if (date) api.traps(date).then(r => setTraps(r.traps)) }, [date])
  const west = useMemo(() => traps.filter(t => t.region === 'Batı Karadeniz'), [traps])
  const obsByYear = useMemo(() => {
    if (!d) return []
    const m: Record<string, Record<string, number>> = {}
    for (const o of d.observations as any[]) {
      if (o.species !== 'Halyomorpha halys' || !o.date) continue
      const y = String(o.date).slice(0, 4)
      m[y] ??= { year: Number(y) } as any
      m[y][o.province] = (m[y][o.province] ?? 0) + 1
    }
    return Object.values(m).sort((a: any, b: any) => a.year - b.year)
  }, [d])
  const pheno = useMemo(() => (d ? (d.phenology as any[]).filter(p => p.year === 2025) : []), [d])
  if (err) return <div className="alert yüksek">{err}</div>
  if (!d) return <p><span className="spinner" /> Yükleniyor…</p>
  const s = d.summary
  const W = s.regions['Batı Karadeniz'], E = s.regions['Doğu Karadeniz']
  const yr = d.yearly_by_region

  return (
    <>
      <h1>Düzce & Sakarya – Batı Karadeniz</h1>
      <p className="lead">Kahverengi kokarcanın en yeni yayıldığı fındık bölgesi. Bu sayfa Düzce ve Sakarya'daki 6 tuzağı,
        gerçek hava verisinden hesaplanan kuşak takvimini ve bölgedeki gerçek vatandaş bilimi gözlemlerini bir araya getirir.</p>

      <div className="grid g4" style={{ marginBottom: '1rem' }}>
        <div className="card stat"><span className="v" style={{ color: '#7b1fa2' }}>{W.gen1_date_mean}</span>
          <span className="l">Batı Karadeniz'de 1. kuşak erginleri (ort. 2023–25). Doğu Karadeniz: {E.gen1_date_mean}</span></div>
        <div className="card stat"><span className="v" style={{ color: '#1565c0' }}>{s.inat_halys_by_province['Sakarya'] ?? 0}</span>
          <span className="l">Sakarya'da iNaturalist kahverengi kokarca gözlemi (gerçek)</span></div>
        <div className="card stat"><span className="v" style={{ color: '#7b1fa2' }}>{s.duzce_inat_halys}</span>
          <span className="l">Düzce'de iNaturalist gözlemi. Resmi kayıtlarda Düzce bulaşık; vatandaş verisi eksik.</span></div>
        <div className="card stat"><span className="v">{yr['2023']?.['Batı Karadeniz'] ? `×${(yr['2025']['Batı Karadeniz'] / yr['2023']['Batı Karadeniz']).toFixed(1)}` : '—'}</span>
          <span className="l">Batı Karadeniz tuzaklarında 2023 → 2025 artış (sentetik istila senaryosu)</span></div>
      </div>

      <div className="alert" style={{ marginBottom: '1rem' }}>
        <b>Düzce'de veri boşluğu:</b> Bakanlık Düzce'yi bulaşık iller arasında sayıyor ve Akçakoca yönüne yayılma bildiriliyor. Buna rağmen iNaturalist'te
        Düzce için doğrulanmış tek bir kahverengi kokarca gözlemi yok (Sakarya'da {s.inat_halys_by_province['Sakarya'] ?? 0}).
        Gördüğünüz kokarcayı <Link to="/harita?bolge=bati">haritadan bildirin</Link>. Şu ana kadar Düzce'den {d.duzce_reports} bildirim var.
      </div>

      <div className="split" style={{ marginBottom: '1rem' }}>
        <div className="card">
          <h2>Bölge haritası <span className="note">noktalar: iNaturalist gözlemleri (il rengine göre)</span></h2>
          <label className="chk" style={{ display: 'flex', marginBottom: '.5rem' }}>Tuzak riski
            <input style={{ flex: 1 }} type="range" min={0} max={Math.max(0, dates.length - 1)} value={idx} onChange={e => setIdx(+e.target.value)} />
            <b>{date ? new Date(date).toLocaleDateString('tr-TR') : ''}</b></label>
          <MapContainer center={[40.9, 30.95]} zoom={window.innerWidth < 600 ? 8 : 9} scrollWheelZoom style={{ height: 430 }}>
            <TileLayer attribution='&copy; OpenStreetMap katkıcıları' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {(d.observations as any[]).map((o, i) => (
              <CircleMarker key={i} center={[o.lat, o.lon]} radius={4} pathOptions={{ color: PROV_COL[o.province] ?? '#555', weight: 0, fillOpacity: 0.8 }}>
                <LTooltip>{SP_SHORT[o.species]} · {o.date} · {o.province}</LTooltip>
                <Popup><a href={o.url} target="_blank" rel="noreferrer">iNaturalist kaydı</a></Popup>
              </CircleMarker>))}
            {west.map(t => (
              <CircleMarker key={t.trap_id} center={[t.lat, t.lon]} radius={13} pathOptions={{ color: '#222', weight: 1.5, fillColor: RISK_COLORS[t.risk_label], fillOpacity: 0.9 }}>
                <LTooltip permanent direction="right" offset={[12, 0]}>{t.trap_name.replace('Düzce ', '').replace('Sakarya ', '')}</LTooltip>
                <Popup><b>{t.trap_name}</b><br />Risk {t.risk.toFixed(0)} – {t.risk_label}<br />Son 7 gün: {Math.round(t.new_7d)}<br />
                  <Link to={`/tuzaklar?tuzak=${t.trap_id}`}>Tuzak grafiğine git →</Link></Popup>
              </CircleMarker>))}
          </MapContainer>
        </div>
        <div className="card">
          <h2>1. kuşak takvimi (2025)</h2>
          <table className="t">
            <thead><tr><th>Konum</th><th>Kışlaktan çıkış</th><th>1. kuşak</th><th>2. kuşak</th><th>Yaz ort.</th></tr></thead>
            <tbody>{[...pheno].sort((a, b) => (a.gen1_date > b.gen1_date ? 1 : -1)).map(p => (
              <tr key={p.trap_id} className={p.region === 'Batı Karadeniz' ? 'best' : ''}>
                <td>{p.trap_name}</td>
                <td>{p.emergence_148dd ? fmt('2025-' + p.emergence_148dd) : '—'}</td>
                <td>{p.gen1_date ? fmt('2025-' + p.gen1_date) : '—'}</td>
                <td>{p.gen2_date ? fmt('2025-' + p.gen2_date) : '—'}</td>
                <td>{p.summer_tmean} °C</td></tr>))}</tbody>
          </table>
          <p className="note">Vurgulu satırlar Batı Karadeniz. Gün-derece: 14,17 °C üstü, 537,6 GD = 1 kuşak. Gün uzunluğuna bağlı diyapoz nedeniyle sahada genellikle 1–2 kuşak görülür.</p>
        </div>
      </div>

      <div className="grid g2" style={{ marginBottom: '1rem' }}>
        <div className="card">
          <h2>Birikmiş gün-derece: Düzce, Sakarya, Ordu (2025)</h2>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={d.dd_2025}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
              <XAxis dataKey="date" tickFormatter={fmt} minTickGap={40} />
              <YAxis />
              <Tooltip labelFormatter={l => new Date(String(l)).toLocaleDateString('tr-TR')} formatter={v => (typeof v === 'number' ? v.toFixed(0) : String(v))} />
              <Legend />
              <ReferenceLine y={537.6} stroke="#999" strokeDasharray="4 4" />
              <ReferenceLine y={1075.2} stroke="#999" strokeDasharray="4 4" />
              <Line isAnimationActive={false} dataKey="DUZ-01" name="Düzce Merkez" stroke="#7b1fa2" strokeWidth={2.5} dot={false} />
              <Line isAnimationActive={false} dataKey="SAK-01" name="Sakarya Hendek" stroke="#1565c0" strokeWidth={2} dot={false} />
              <Line isAnimationActive={false} dataKey="ORD-01" name="Ordu Merkez" stroke="#e07a1f" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <p className="note">Hava verisi Open-Meteo, gerçek. Düzce ovası Ordu'dan daha erken ısınıyor. Bu yüzden bahçe gözlemine Temmuz başında başlanmalı.</p>
        </div>
        <div className="card">
          <h2>Bölgede kahverengi kokarca gözlemleri (iNaturalist)</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={obsByYear}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
              <XAxis dataKey="year" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Legend />
              {Object.keys(PROV_COL).map(p => <Bar isAnimationActive={false} key={p} dataKey={p} stackId="a" fill={PROV_COL[p]} />)}
            </BarChart>
          </ResponsiveContainer>
          <p className="note">Doğrulanabilir gözlemler, il sınırına göre. 2026 verisi yıl içindeki kayıtları içerir.</p>
        </div>
      </div>

      <div className="grid g2">
        <div className="card">
          <h2>Haftalık yakalama: Düzce ve Sakarya tuzakları (2025)<span className="sim">sentetik</span></h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.weekly_west}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
              <XAxis dataKey="week" tickFormatter={fmt} minTickGap={30} />
              <YAxis />
              <Tooltip labelFormatter={l => 'Hafta: ' + new Date(String(l)).toLocaleDateString('tr-TR')} />
              <Legend />
              {Object.keys(TRAP_COL).map(t => <Bar isAnimationActive={false} key={t} dataKey={t} stackId="w" fill={TRAP_COL[t]} />)}
            </BarChart>
          </ResponsiveContainer>
          <p className="note">Tuzak sayımları gerçek hava verisine bağlı sentetik bir modelden gelir. Batı Karadeniz'de istila yeni olduğu için yoğunluk yıldan yıla artacak şekilde kurgulandı (2023: {Math.round(yr['2023']?.['Batı Karadeniz'] ?? 0)}, 2025: {Math.round(yr['2025']?.['Batı Karadeniz'] ?? 0)} adet).</p>
        </div>
        <div className="card">
          <h2>Bölgede neler yapılıyor?</h2>
          <ul style={{ paddingLeft: '1.1rem', margin: 0 }}>
            {SOURCES.map(x => <li key={x.u} style={{ marginBottom: '.35rem' }}><a href={x.u} target="_blank" rel="noreferrer">{x.t}</a></li>)}
          </ul>
          <p className="note">Asistana "Düzce'de kahverengi kokarca var mı?" ya da "Akçakoca'da ne zaman tuzak kontrolü yapmalıyım?" diye sorabilirsiniz.</p>
        </div>
      </div>
    </>
  )
}
