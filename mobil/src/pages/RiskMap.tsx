import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CircleMarker, LayersControl, LayerGroup, MapContainer, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { api, RISK_COLORS, type Trap } from '../api'
import { Geolocation } from '@capacitor/geolocation'
import { getMode } from '../platform'

type G = { species: string; country: string; lat: number; lon: number; date: string; locality: string }
type R = { id: number; created: string; lat: number; lon: number; species: string; count: number; note: string }
const SP_COL: Record<string, string> = { 'Halyomorpha halys': '#d35400', 'Palomena prasina': '#27ae60', 'Nezara viridula': '#16a085' }

const VIEWS: Record<string, { label: string; center: [number, number]; zoom: number }> = {
  tum: { label: 'Tüm Karadeniz', center: [41.0, 34.6], zoom: 6 },
  bati: { label: 'Düzce – Sakarya', center: [40.92, 30.95], zoom: 9 },
  dogu: { label: 'Ordu – Giresun – Trabzon', center: [41.0, 38.3], zoom: 8 },
}

/** Dar (telefon) ekranda aynı bölgenin tamamı görünsün diye bir kademe uzaklaş. */
const fit = (z: number) => (typeof window !== 'undefined' && window.innerWidth < 600 ? z - 1 : z)

function FlyTo({ view }: { view: string }) {
  const map = useMap()
  useEffect(() => { const v = VIEWS[view] ?? VIEWS.tum; map.flyTo(v.center, fit(v.zoom), { duration: 0.8 }) }, [view, map])
  return null
}

function Picker({ onPick }: { onPick: (lat: number, lon: number) => void }) {
  useMapEvents({ click: e => onPick(e.latlng.lat, e.latlng.lng) })
  return null
}

export default function RiskMap() {
  const [dates, setDates] = useState<string[]>([])
  const [idx, setIdx] = useState(0)
  const [traps, setTraps] = useState<Trap[]>([])
  const [gbif, setGbif] = useState<G[]>([])
  const [reports, setReports] = useState<R[]>([])
  const [pick, setPick] = useState<{ lat: number; lon: number } | null>(null)
  const [form, setForm] = useState({ species: 'halyomorpha_halys', count: 1, note: '' })
  const [msg, setMsg] = useState('')
  const [params] = useSearchParams()
  const [view, setView] = useState(params.get('bolge') ?? 'tum')
  const [regionObs, setRegionObs] = useState<{ province: string; species: string; lat: number; lon: number; date: string }[]>([])

  useEffect(() => {
    api.traps().then(r => {
      const ds = r.dates.filter(d => d >= '2025-06-01')
      setDates(ds)
      setIdx(Math.max(0, ds.indexOf('2025-07-13')))
    })
    api.gbif().then(setGbif)
    api.reports().then(setReports)
    api.region().then(r => setRegionObs(r.observations)).catch(() => {})
  }, [])
  const date = dates[idx]
  useEffect(() => { if (date) api.traps(date).then(r => setTraps(r.traps)) }, [date])
  const gb = useMemo(() => gbif.filter(g => g.lat > 36 && g.lat < 43.5 && g.lon > 26 && g.lon < 46), [gbif])

  async function send() {
    if (!pick) return
    await api.addReport({ lat: pick.lat, lon: pick.lon, ...form })
    setMsg(getMode() === 'server' ? 'Bildiriminiz kaydedildi. Teşekkürler!' : 'Bildiriminiz telefonda kaydedildi (çevrimdışı). Teşekkürler!'); setPick(null)
    api.reports().then(setReports)
  }

  const [locBusy, setLocBusy] = useState(false)
  async function myLocation() {
    setLocBusy(true); setMsg('')
    try {
      const p = await Geolocation.getCurrentPosition({ enableHighAccuracy: true, timeout: 15000 })
      setPick({ lat: p.coords.latitude, lon: p.coords.longitude })
    } catch (e) {
      const m = String((e as Error).message ?? e)
      setMsg(/denied|permission/i.test(m) ? 'Konum izni verilmedi. Haritaya dokunarak konumu elle seçebilirsiniz.'
        : 'Konum alınamadı (GPS kapalı olabilir). Haritaya dokunarak konumu elle seçebilirsiniz.')
    } finally { setLocBusy(false) }
  }

  return (
    <>
      <h1>Bölgesel risk haritası</h1>
      <p className="lead">Tuzakların seçilen tarihteki bulanık risk düzeyi, GBIF'teki <b>gerçek</b> tür gözlemleri ve kullanıcı
        bildirimleri. Haritaya tıklayarak kokarca gördüğünüz yeri bildirebilirsiniz.</p>
      <div className="split">
        <div className="card">
          <div className="row" style={{ marginBottom: '.6rem' }}>
            <label className="chk" style={{ flex: 1 }}>Tarih
              <input style={{ flex: 1 }} type="range" min={0} max={Math.max(0, dates.length - 1)} value={idx} onChange={e => setIdx(+e.target.value)} />
              <b>{date ? new Date(date).toLocaleDateString('tr-TR') : ''}</b></label>
          </div>
          <div className="row" style={{ marginBottom: '.6rem' }}>
            {Object.entries(VIEWS).map(([k, v]) => (
              <button key={k} className={`btn ${view === k ? '' : 'ghost'}`} onClick={() => setView(k)}>{v.label}</button>))}
          </div>
          <MapContainer center={VIEWS[view]?.center ?? VIEWS.tum.center} zoom={fit(VIEWS[view]?.zoom ?? 6)} scrollWheelZoom>
            <FlyTo view={view} />
            <TileLayer attribution='&copy; OpenStreetMap katkıcıları' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <Picker onPick={(lat, lon) => { setPick({ lat, lon }); setMsg('') }} />
            <LayersControl position="topright">
              {Object.keys(SP_COL).map(sp => (
                <LayersControl.Overlay key={sp} checked={sp === 'Halyomorpha halys'} name={`GBIF: ${sp}`}>
                  <LayerGroup>
                    {gb.filter(g => g.species === sp).map((g, i) => (
                      <CircleMarker key={i} center={[g.lat, g.lon]} radius={3} pathOptions={{ color: SP_COL[sp], weight: 0, fillOpacity: 0.65 }}>
                        <Tooltip>{sp} · {g.date} · {g.locality}</Tooltip>
                      </CircleMarker>))}
                  </LayerGroup>
                </LayersControl.Overlay>))}
              <LayersControl.Overlay checked name="iNaturalist: Düzce–Sakarya ve komşu iller">
                <LayerGroup>
                  {regionObs.map((o, i) => (
                    <CircleMarker key={i} center={[o.lat, o.lon]} radius={4} pathOptions={{ color: '#6a1b9a', weight: 0, fillOpacity: 0.8 }}>
                      <Tooltip>{o.species} · {o.date} · {o.province}</Tooltip>
                    </CircleMarker>))}
                </LayerGroup>
              </LayersControl.Overlay>
              <LayersControl.Overlay checked name="Kullanıcı bildirimleri">
                <LayerGroup>
                  {reports.map(r => (
                    <CircleMarker key={r.id} center={[r.lat, r.lon]} radius={7} pathOptions={{ color: '#222', fillColor: '#7a4e25', fillOpacity: 0.9, weight: 1 }}>
                      <Popup>{r.count} adet · {r.species}<br />{r.note}<br /><small>{r.created}</small></Popup>
                    </CircleMarker>))}
                </LayerGroup>
              </LayersControl.Overlay>
            </LayersControl>
            {traps.map(t => (
              <CircleMarker key={t.trap_id} center={[t.lat, t.lon]} radius={view === 'tum' ? 10 : 15}
                pathOptions={{ color: '#222', weight: 1.5, fillColor: RISK_COLORS[t.risk_label], fillOpacity: 0.9 }}>
                <Popup>
                  <b>{t.trap_name}</b> ({t.trap_id})<br />
                  Risk: <b>{t.risk.toFixed(0)}</b> – {t.risk_label}<br />
                  Son 7 gün: {Math.round(t.new_7d)} H. halys<br />
                  Birikmiş GD: {t.cum_dd.toFixed(0)} · kuşak {t.generation.toFixed(2)}<br />
                  <i>{t.source}</i>
                </Popup>
              </CircleMarker>))}
            {pick && <CircleMarker center={[pick.lat, pick.lon]} radius={8} pathOptions={{ color: '#000', dashArray: '3', fillOpacity: 0 }} />}
          </MapContainer>
          <div className="legend" style={{ marginTop: '.5rem' }}>
            <span><i style={{ background: RISK_COLORS['düşük'] }} />düşük risk</span>
            <span><i style={{ background: RISK_COLORS.orta }} />orta</span>
            <span><i style={{ background: RISK_COLORS['yüksek'] }} />yüksek</span>
            {Object.entries(SP_COL).map(([k, c]) => <span key={k}><i style={{ background: c, borderRadius: 99 }} />{k} (GBIF)</span>)}
            <span><i style={{ background: '#6a1b9a', borderRadius: 99 }} />iNaturalist (Batı Karadeniz)</span>
          </div>
        </div>
        <div className="grid">
          <div className="card">
            <h2>Tuzaklar – {date ? new Date(date).toLocaleDateString('tr-TR') : ''}</h2>
            <table className="t">
              <thead><tr><th>Tuzak</th><th>7 gün</th><th>Kuşak</th><th>Risk</th></tr></thead>
              <tbody>{[...traps].filter(t => view === 'tum' || (view === 'bati' ? t.region === 'Batı Karadeniz' : t.region !== 'Batı Karadeniz')).sort((a, b) => b.risk - a.risk).map(t => (
                <tr key={t.trap_id}><td>{t.trap_name}</td><td>{Math.round(t.new_7d)}</td><td>{t.generation.toFixed(2)}</td>
                  <td><span className={`badge b-${t.risk_label}`}>{t.risk.toFixed(0)}</span></td></tr>))}</tbody>
            </table>
          </div>
          <div className="card">
            <h2>Kokarca bildir</h2>
            {!pick && <p className="muted">Konumu seçmek için haritaya dokunun ya da bulunduğunuz yeri kullanın.</p>}
            <button className="btn ghost" style={{ marginBottom: '.6rem' }} disabled={locBusy} onClick={myLocation}>
              {locBusy ? 'Konum alınıyor…' : '📍 Konumumu kullan'}</button>
            {pick && (
              <div className="grid">
                <div className="note">Konum: {pick.lat.toFixed(4)}, {pick.lon.toFixed(4)}</div>
                <select value={form.species} onChange={e => setForm({ ...form, species: e.target.value })}>
                  <option value="halyomorpha_halys">Kahverengi kokarca</option>
                  <option value="palomena_prasina">Yeşil kokarca</option>
                  <option value="nezara_viridula">Güney yeşil kokarcası</option>
                </select>
                <input type="number" min={0} value={form.count} onChange={e => setForm({ ...form, count: +e.target.value })} />
                <textarea rows={2} placeholder="Not (bahçe, ev, depo…)" value={form.note} onChange={e => setForm({ ...form, note: e.target.value })} />
                <button className="btn" onClick={send}>Gönder</button>
              </div>)}
            {msg && <div className="alert düşük" style={{ marginTop: '.5rem' }}>{msg}</div>}
          </div>
          <div className="card note">GBIF verisi: Türkiye, Gürcistan, Bulgaristan ve Yunanistan'daki koordinatlı gözlemler ({gb.length} kayıt, çoğu iNaturalist
            araştırma düzeyi). Mor noktalar Düzce, Sakarya ve komşu illerdeki iNaturalist gözlemleridir. Tuzak konumları ve ORD-01 dışındaki sayımlar simüledir.</div>
        </div>
      </div>
    </>
  )
}
