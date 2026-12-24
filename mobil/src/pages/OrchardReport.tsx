import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type EventRow, type OrchardRow, type ScanRow } from '../api'
import { toast } from '../components/Toast'
import { printPage, saveFile, shareFile } from '../lib/device'
import { fileName, orchardCsv } from '../lib/exporter'
import { byTree, dayOf, effect, treeName } from '../lib/plan'
import { step, STEPS } from '../orchardScale'
import { KINDS } from './Journal'

const day = (s: string) => new Date(dayOf(s)).toLocaleDateString('tr-TR')
const num = (n: number) => n.toFixed(1).replace('.', ',')

/** Yazdırılabilir bahçe raporu ve Excel dosyası */
export default function OrchardReport() {
  const [params] = useSearchParams()
  const [d, setD] = useState<{ o: OrchardRow; scans: ScanRow[]; events: EventRow[] } | null>(null)
  const [err, setErr] = useState('')
  const id = Number(params.get('id'))
  useEffect(() => {
    if (!id) { setErr('Bahçe seçilmedi.'); return }
    Promise.all([api.orchard(id), api.events(id)]).then(([a, events]) => setD({ o: a.orchard, scans: a.scans, events })).catch(e => setErr((e as Error).message))
  }, [id])
  const trees = useMemo(() => d ? byTree(d.scans) : new Map<string, ScanRow[]>(), [d])
  if (err) return <div className="alert yüksek">{err} <Link to="/bahce">Bahçe haritasına dön</Link></div>
  if (!d) return <p><span className="spinner" /> Hazırlanıyor…</p>
  const { o, scans, events } = d, last = [...trees.values()].map(v => v[v.length - 1]), total = last.reduce((t, s) => t + s.halys, 0)
  const top = last.filter(s => s.halys > 0).sort((a, b) => b.halys - a.halys).slice(0, 10)
  const csv = () => new Blob([orchardCsv(o, scans, events)], { type: 'text/csv' })
  const run = (f: () => Promise<string | null>) => f().then(m => { if (m) toast(m) }).catch(e => toast(`Olmadı: ${(e as Error).message}`))
  return (
    <>
      <div className="row noprint" style={{ marginBottom: '1rem' }}>
        <button className="btn" onClick={() => run(async () => { await printPage(); return null })}>Yazdır ya da PDF yap</button>
        <button className="btn ghost" onClick={() => run(async () => await saveFile(fileName(o.name, 'csv'), csv()) ? 'Excel dosyası kaydedildi' : null)}>Excel dosyası indir</button>
        <button className="btn ghost" onClick={() => run(async () => { const r = await shareFile(fileName(o.name, 'csv'), csv(), `${o.name} bahçe kayıtları`); return r === 'indirildi' ? 'Bu tarayıcıda paylaşma yok, dosya indirildi' : null })}>Paylaş</button>
        <Link to={`/bahce?id=${o.id}`}>Haritaya dön</Link>
      </div>
      <article className="card report">
        <h1>{o.name}: bahçe raporu</h1>
        <p className="muted">{new Date().toLocaleDateString('tr-TR')} · {o.rows} sıra × {o.cols} ağaç{scans.length > 0 && ` · taramalar ${day(scans[0].created)} – ${day(scans[scans.length - 1].created)}`}</p>
        <table className="t kv"><tbody>
          <tr><td>Taranan ağaç</td><td>{last.length} / {o.rows * o.cols}</td></tr>
          <tr><td>Son taramalardaki toplam kahverengi kokarca</td><td>{total}</td></tr>
          <tr><td>Taranan ağaç başına</td><td>{last.length ? num(total / last.length) : '—'}</td></tr>
          <tr><td>Yumurta ya da yavru kümesi görülen ağaç</td><td>{last.filter(s => s.eggs > 0).length}</td></tr>
          <tr><td>Kaydedilen tuzak kontrolü</td><td>{events.filter(e => e.kind === 'tuzak').length}</td></tr>
        </tbody></table>
        <h2>Bahçe haritası (her ağacın son sayısı)</h2>
        <div className="orchard-wrap"><div className="orchard mini" style={{ gridTemplateColumns: `1.6rem repeat(${o.cols}, minmax(1.4rem, 1fr))` }}>
          <span />{Array.from({ length: o.cols }, (_, c) => <span key={c} className="ax">{c + 1}</span>)}
          {Array.from({ length: o.rows }, (_, r) => [<span key={`r${r}`} className="ax">{r + 1}</span>, ...Array.from({ length: o.cols }, (_, c) => {
            const s = trees.get(`${r}-${c}`)?.at(-1), st = s && step(s.halys)
            return <span key={`${r}-${c}`} className="tree" style={st ? { background: st.bg, color: st.fg } : undefined}>{s ? s.halys : ''}</span> })])}
        </div></div>
        <div className="legend" style={{ margin: '.5rem 0 1rem' }}>{STEPS.map(s => <span key={s.label}><i style={{ background: s.bg }} />{s.label}</span>)}<span>boş: taranmadı</span></div>
        {top.length > 0 && <><h2>En yoğun ağaçlar</h2>
          <table className="t"><thead><tr><th>Yer</th><th>Kahverengi</th><th>Yeşil</th><th>Küme</th><th>Önceki</th><th>Tarih</th></tr></thead><tbody>
            {top.map(s => { const v = trees.get(`${s.row}-${s.col}`)!; return <tr key={s.id}><td>{treeName(s.row, s.col)}</td><td>{s.halys}</td><td>{s.green}</td><td>{s.eggs}</td><td>{v.length > 1 ? v[v.length - 2].halys : '—'}</td><td>{day(s.created)}</td></tr> })}</tbody></table></>}
        <h2>Günlük</h2>
        {events.length === 0 ? <p className="muted">Kayıt yok.</p> : <table className="t left"><thead><tr><th>Tarih</th><th>Kayıt</th><th>Ayrıntı</th></tr></thead><tbody>
          {events.map(e => { const f = e.kind === 'mücadele' ? effect(e, scans) : null; return <tr key={e.id}><td>{day(e.date)}</td><td>{KINDS.find(k => k.id === e.kind)?.label}</td>
            <td>{e.count !== null && `${e.count} yeni kokarca. `}{e.row !== null && e.col !== null && `${treeName(e.row, e.col)}. `}{e.note}{f && ` (Ağaç başına önce ${num(f.before)}, sonra ${num(f.after)}; ${f.n} ağaç)`}</td></tr> })}</tbody></table>}
        <p className="note">Sayılar yapay zekâ tahmini ya da elle sayımdır; yaprak arkasındaki böcek görünmeyebilir. Bu rapor ilaçlama önerisi değildir.
          Mücadele kararı için il ya da ilçe tarım müdürlüğüne danışın.</p>
      </article>
    </>
  )
}
