import { useEffect, useMemo, useState } from 'react'
import { Area, Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useSearchParams } from 'react-router-dom'
import { api, RISK_COLORS, type SeriesPoint, type Trap } from '../api'

const fmt = (d: string) => new Date(d).toLocaleDateString('tr-TR', { day: '2-digit', month: 'short' })

export default function Traps() {
  const [traps, setTraps] = useState<Trap[]>([])
  const [params] = useSearchParams()
  const [sel, setSel] = useState(params.get('tuzak') ?? 'ORD-01')
  const [series, setSeries] = useState<SeriesPoint[]>([])
  const [err, setErr] = useState('')

  useEffect(() => { api.traps().then(r => setTraps(r.traps)).catch(e => setErr(String(e.message))) }, [])
  useEffect(() => { api.series(sel).then(r => setSeries(r.series)).catch(e => setErr(String(e.message))) }, [sel])

  const season = useMemo(() => series.filter(p => p.date >= '2025-06-01'), [series])
  const alerts = useMemo(() => {
    const out: { date: string; level: string; v: number }[] = []
    let prev = 'düşük'
    for (const p of season) {
      if (p.risk_label !== prev && p.risk_label !== 'düşük') out.push({ date: p.date, level: p.risk_label, v: p.new_7d })
      prev = p.risk_label
    }
    return out
  }, [season])
  const cur = traps.find(t => t.trap_id === sel)
  const totals = useMemo(() => ({
    total: season.reduce((a, p) => a + (p.new_halys || 0), 0),
    peak: season.reduce((m, p) => (p.new_7d > m.new_7d ? p : m), season[0] ?? ({ new_7d: 0, date: '' } as SeriesPoint)),
    highDays: season.filter(p => p.risk_label === 'yüksek').length,
  }), [season])

  return (
    <>
      <h1>Tuzak izleme ve erken uyarı</h1>
      <p className="lead">Her tuzaktaki yeni yakalanan kahverengi kokarca sayısı, gün-derece ile hesaplanan kuşak durumu ve
        bulanık mantık risk skoru. <b>ORD-01</b> tuzağının sayıları kameradaki görüntülerden modelle çıkarıldı (tarihleri simüle).
        Diğer tuzaklar (Düzce ve Sakarya'daki 6 tuzak dahil) gerçek hava verisine dayalı sentetik modeldir.</p>
      {err && <div className="alert yüksek">{err}</div>}

      {['Batı Karadeniz', 'Orta Karadeniz', 'Doğu Karadeniz'].map(reg => (
      <div className="row" key={reg} style={{ marginBottom: '.5rem' }}>
        <span className="note" style={{ width: 120 }}>{reg}</span>
        {traps.filter(t => t.region === reg).map(t => (
          <button key={t.trap_id} className={`btn ${t.trap_id === sel ? '' : 'ghost'}`} onClick={() => setSel(t.trap_id)}>
            {t.trap_id} <span className="badge" style={{ background: RISK_COLORS[t.risk_label], marginLeft: 6 }}>{t.risk_label}</span>
          </button>
        ))}
      </div>))}
      <div style={{ marginBottom: '.5rem' }} />

      <div className="grid g4" style={{ marginBottom: '1rem' }}>
        <div className="card stat"><span className="v">{cur?.trap_name ?? '—'}</span><span className="l">{cur ? `${cur.lat.toFixed(3)}, ${cur.lon.toFixed(3)} · ${cur.elevation} m` : ''}</span></div>
        <div className="card stat"><span className="v" style={{ color: 'var(--halys)' }}>{Math.round(totals.total)}</span><span className="l">Sezon boyunca yeni H. halys</span></div>
        <div className="card stat"><span className="v">{totals.peak ? Math.round(totals.peak.new_7d) : 0}</span><span className="l">En yüksek 7 günlük yakalama {totals.peak?.date ? `(${fmt(totals.peak.date)})` : ''}</span></div>
        <div className="card stat"><span className="v" style={{ color: 'var(--high)' }}>{totals.highDays}</span><span className="l">Yüksek riskli gün</span></div>
      </div>

      <div className="card" style={{ marginBottom: '1rem' }}>
        <h2>Yakalama ve risk{cur?.source.includes('simüle') && <span className="sim">tarih simüle</span>}{cur?.source.includes('sentetik') && <span className="sim">sentetik</span>}</h2>
        <ResponsiveContainer width="100%" height={330}>
          <ComposedChart data={season} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
            <XAxis dataKey="date" tickFormatter={fmt} minTickGap={30} />
            <YAxis yAxisId="c" label={{ value: 'adet', angle: -90, position: 'insideLeft' }} />
            <YAxis yAxisId="r" orientation="right" domain={[0, 100]} label={{ value: 'risk', angle: 90, position: 'insideRight' }} />
            <ReferenceArea yAxisId="r" y1={60} y2={100} fill="#c62828" fillOpacity={0.05} />
            <ReferenceArea yAxisId="r" y1={35} y2={60} fill="#c98a00" fillOpacity={0.05} />
            <Tooltip labelFormatter={l => new Date(String(l)).toLocaleDateString('tr-TR')} formatter={(v) => (typeof v === 'number' ? v.toFixed(1) : String(v))} />
            <Legend />
            <Bar isAnimationActive={false} yAxisId="c" dataKey="new_halys" name="Günlük yeni" fill="#e9b36b" />
            <Line isAnimationActive={false} yAxisId="c" dataKey="new_7d" name="Son 7 gün" stroke="#a86d36" dot={false} strokeWidth={2} />
            <Line isAnimationActive={false} yAxisId="r" dataKey="risk" name="Bulanık risk" stroke="#c62828" dot={false} strokeWidth={2} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="grid g2">
        <div className="card">
          <h2>Gün-derece ve kuşak</h2>
          <ResponsiveContainer width="100%" height={240}>
            <ComposedChart data={season}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
              <XAxis dataKey="date" tickFormatter={fmt} minTickGap={30} />
              <YAxis />
              <Tooltip labelFormatter={l => new Date(String(l)).toLocaleDateString('tr-TR')} formatter={(v) => (typeof v === 'number' ? v.toFixed(0) : String(v))} />
              <Area isAnimationActive={false} dataKey="cum_dd" name="Birikmiş GD" stroke="#3e7a3f" fill="#3e7a3f" fillOpacity={0.15} />
              <ReferenceLine y={537.6} stroke="#999" strokeDasharray="4 4" label={{ value: '1. kuşak (537.6 GD)', position: 'insideTopLeft', fontSize: 11 }} />
              <ReferenceLine y={1075.2} stroke="#999" strokeDasharray="4 4" label={{ value: '2. kuşak', position: 'insideTopLeft', fontSize: 11 }} />
            </ComposedChart>
          </ResponsiveContainer>
          <p className="note">Kahverengi kokarca 14,17 °C'nin üzerindeki her derece için gelişir. 537,6 gün-derece birikince bir kuşak ergin olur (Nielsen vd. 2008).
            Hava verisi: Open-Meteo, gerçek.</p>
        </div>
        <div className="card">
          <h2>Uyarı geçmişi</h2>
          {alerts.length === 0 && <p className="muted">Bu sezonda uyarı yok.</p>}
          <table className="t">
            <thead><tr><th>Tarih</th><th>Düzey</th><th>Son 7 gün</th></tr></thead>
            <tbody>{alerts.slice(-12).reverse().map(a => (
              <tr key={a.date}><td>{new Date(a.date).toLocaleDateString('tr-TR')}</td>
                <td><span className={`badge b-${a.level}`}>{a.level}</span></td><td>{Math.round(a.v)}</td></tr>))}</tbody>
          </table>
        </div>
      </div>
    </>
  )
}
