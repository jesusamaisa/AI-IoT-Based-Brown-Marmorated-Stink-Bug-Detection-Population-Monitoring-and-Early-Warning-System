import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type EventRow, type OrchardBackup, type OrchardRow, type ScanRow } from '../api'
import { toast } from '../components/Toast'
import TreeChart from '../components/TreeChart'
import { step, STEPS } from '../orchardScale'

const day = (s: string) => new Date(s).toLocaleDateString('tr-TR')

export default function Orchard() {
  const [list, setList] = useState<OrchardRow[] | null>(null)
  const [params, setParams] = useSearchParams()
  const [scans, setScans] = useState<ScanRow[]>([])
  const [events, setEvents] = useState<EventRow[]>([])
  const [sel, setSel] = useState<{ r: number; c: number } | null>(null)
  const [form, setForm] = useState({ name: '', rows: 6, cols: 10 })
  const [adding, setAdding] = useState(false)
  const [manual, setManual] = useState(0)
  const [err, setErr] = useState('')

  const id = Number(params.get('id')) || list?.[0]?.id || 0
  const o = list?.find(x => x.id === id)

  const loadList = useCallback(() => api.orchards().then(setList).catch(e => { setErr(e.message); setList([]) }), [])
  const loadScans = useCallback(() => { if (id) Promise.all([api.orchard(id), api.events(id)]).then(([d, e]) => { setScans(d.scans); setEvents(e) }).catch(e => setErr(e.message)) }, [id])
  useEffect(() => { loadList() }, [loadList])
  useEffect(() => { setSel(null); loadScans() }, [loadScans])

  const byTree = useMemo(() => {
    const m = new Map<string, ScanRow[]>()
    for (const s of scans) m.set(`${s.row}-${s.col}`, [...(m.get(`${s.row}-${s.col}`) ?? []), s])
    return m
  }, [scans])
  const last = (r: number, c: number) => byTree.get(`${r}-${c}`)?.at(-1)

  const stats = useMemo(() => {
    if (!o) return null
    const ls = [...byTree.values()].map(v => v[v.length - 1])
    const edge = ls.filter(s => s.row === 0 || s.col === 0 || s.row === o.rows - 1 || s.col === o.cols - 1)
    const inner = ls.filter(s => !edge.includes(s))
    const avg = (a: ScanRow[]) => a.length ? a.reduce((t, s) => t + s.halys, 0) / a.length : null
    return { n: ls.length, total: ls.reduce((t, s) => t + s.halys, 0), avg: avg(ls), edge: avg(edge), inner: avg(inner),
      top: [...ls].filter(s => s.halys > 0).sort((a, b) => b.halys - a.halys).slice(0, 5) }
  }, [byTree, o])

  async function add() {
    setErr('')
    try {
      const r = await api.addOrchard({ ...form, name: form.name.trim() })
      await loadList(); setAdding(false); setForm({ name: '', rows: 6, cols: 10 }); setParams({ id: String(r.id) })
    } catch (e) { setErr((e as Error).message) }
  }
  async function addManual() {
    if (!sel || !o) return
    try { await api.addScan(o.id, { row: sel.r, col: sel.c, halys: manual, green: 0, other: 0, eggs: 0, source: 'elle', note: '' }); setManual(0); loadScans() }
    catch (e) { setErr((e as Error).message) }
  }
  async function del(sid: number) {
    const s = scans.find(x => x.id === sid)
    if (!o || !s) return
    try {
      await api.delScan(o.id, sid); loadScans()
      toast('Tarama kaydı silindi', () => undo({ ...o, scans: [s], events: [] }))
    } catch (e) { setErr((e as Error).message) }
  }
  /** Geri alma: silineni yedekten yükleme yoluyla, eski tarihiyle geri koyar */
  async function undo(b: OrchardBackup) {
    try { await api.restore({ app: 'kokarca', version: 1, orchards: [b] }); await loadList(); loadScans() } catch (e) { setErr((e as Error).message) }
  }
  async function delOrchard() {
    if (!o || !window.confirm(`"${o.name}" bahçesi, ${scans.length} tarama ve ${events.length} günlük kaydıyla birlikte silinsin mi?`)) return
    try {
      await api.delOrchard(o.id); setParams({}); setScans([]); setEvents([]); await loadList()
      toast(`${o.name} silindi`, () => undo({ ...o, scans, events }))
    } catch (e) { setErr((e as Error).message) }
  }

  if (!list) return <p><span className="spinner" /> Yükleniyor…</p>
  const showForm = adding || list.length === 0
  const hist = sel ? byTree.get(`${sel.r}-${sel.c}`) ?? [] : []

  return (
    <>
      <h1>Bahçe haritası</h1>
      <p className="lead">Her kare bir fındık ocağıdır. Ağaç taramalarını kaydettikçe kokarcanın bahçenin neresinde yoğunlaştığı görünür.</p>
      {err && <div className="alert yüksek" style={{ marginBottom: '1rem' }}>Hata: {err}</div>}

      <div className="row" style={{ marginBottom: '1rem' }}>
        {list.map(x => <button key={x.id} className={`btn ${x.id === id ? '' : 'ghost'}`} onClick={() => setParams({ id: String(x.id) })}>{x.name}</button>)}
        {list.length > 0 && <button className="btn ghost" onClick={() => setAdding(!adding)}>{adding ? 'Vazgeç' : '+ Yeni bahçe'}</button>}
        {o && <Link className="btn ghost" to={`/bahce-raporu?id=${o.id}`}>Bahçe raporu</Link>}
      </div>

      {showForm && <div className="card" style={{ marginBottom: '1rem', maxWidth: 520 }}>
        <h2>Bahçe ekle</h2>
        <div className="grid">
          <input type="text" placeholder="Bahçe adı (ör. Aşağı bahçe)" maxLength={80} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} />
          <div className="row">
            <label className="chk">Sıra sayısı <input type="number" min={1} max={60} value={form.rows} onChange={e => setForm({ ...form, rows: +e.target.value })} style={{ width: '5rem' }} /></label>
            <label className="chk">Sıradaki ağaç <input type="number" min={1} max={60} value={form.cols} onChange={e => setForm({ ...form, cols: +e.target.value })} style={{ width: '5rem' }} /></label>
          </div>
          <button className="btn" disabled={!form.name.trim() || form.rows < 1 || form.cols < 1 || form.rows > 60 || form.cols > 60} onClick={add}>Bahçeyi oluştur</button>
        </div>
      </div>}

      {o && stats && <div className="split">
        <div className="card">
          <div className="orchard-wrap">
            <div className="orchard" style={{ gridTemplateColumns: `1.6rem repeat(${o.cols}, minmax(1.9rem, 1fr))` }}>
              <span />
              {Array.from({ length: o.cols }, (_, c) => <span key={c} className="ax">{c + 1}</span>)}
              {Array.from({ length: o.rows }, (_, r) => [
                <span key={`r${r}`} className="ax">{r + 1}</span>,
                ...Array.from({ length: o.cols }, (_, c) => {
                  const s = last(r, c), st = s && step(s.halys)
                  return <button key={`${r}-${c}`} className={`tree ${sel?.r === r && sel.c === c ? 'on' : ''}`}
                    style={st ? { background: st.bg, color: st.fg } : undefined} onClick={() => setSel({ r, c })}
                    aria-label={`Sıra ${r + 1}, ağaç ${c + 1}: ${s ? `${s.halys} kokarca` : 'taranmadı'}`}>{s ? s.halys : ''}</button>
                })])}
            </div>
          </div>
          <div className="legend" style={{ marginTop: '.7rem' }}>
            {STEPS.map(s => <span key={s.label}><i style={{ background: s.bg }} />{s.label}</span>)}
            <span><i style={{ border: '1px dashed #999' }} />taranmadı</span>
          </div>
          <p className="note">Sayılar her ağacın son taramasındaki kahverengi kokarcadır. Renkler yalnızca karşılaştırma içindir, ilaçlama eşiği değildir.</p>
        </div>

        <div className="grid">
          <div className="grid g3">
            <div className="card stat"><span className="v">{stats.n}/{o.rows * o.cols}</span><span className="l">Taranan ağaç</span></div>
            <div className="card stat"><span className="v" style={{ color: 'var(--halys)' }}>{stats.total}</span><span className="l">Toplam kokarca</span></div>
            <div className="card stat"><span className="v">{stats.avg === null ? '—' : stats.avg.toFixed(1).replace('.', ',')}</span><span className="l">Ağaç başına</span></div>
          </div>

          {sel && <div className="card">
            <h2>Sıra {sel.r + 1}, ağaç {sel.c + 1}</h2>
            <Link className="btn" to={`/agac-tara?bahce=${o.id}&sira=${sel.r + 1}&agac=${sel.c + 1}`}>Bu ağacı tara</Link>
            <div className="row" style={{ margin: '.8rem 0' }}>
              <label className="chk">Elle sayım <input type="number" min={0} value={manual} onChange={e => setManual(Math.max(0, +e.target.value))} style={{ width: '5rem' }} /></label>
              <button className="btn ghost" onClick={addManual}>Ekle</button>
            </div>
            {hist.length > 1 && <TreeChart data={hist.map(s => ({ t: new Date(s.created).getTime(), v: s.halys }))} label="Kahverengi kokarca"
              events={events.filter(e => e.row === null || (e.row === sel.r && e.col === sel.c))} />}
            {hist.length === 0 ? <p className="muted">Bu ağaç henüz taranmadı.</p> :
              <table className="t dar"><thead><tr><th>Tarih</th><th>Kahverengi</th><th>Yeşil</th><th>Küme</th><th>Kaynak</th><th /></tr></thead>
                <tbody>{[...hist].reverse().map(s => <tr key={s.id}><td>{day(s.created)}</td><td>{s.halys}</td><td>{s.green}</td><td>{s.eggs}</td><td>{s.source}</td>
                  <td><button className="btn ghost sm" onClick={() => del(s.id)}>Sil</button></td></tr>)}</tbody></table>}
          </div>}

          {stats.top.length > 0 && <div className="card">
            <h2>En yoğun ağaçlar</h2>
            <table className="t"><thead><tr><th>Yer</th><th>Kokarca</th><th>Tarih</th></tr></thead>
              <tbody>{stats.top.map(s => <tr key={s.id} style={{ cursor: 'pointer' }} onClick={() => setSel({ r: s.row, c: s.col })}>
                <td>Sıra {s.row + 1}, ağaç {s.col + 1}</td><td>{s.halys}</td><td>{day(s.created)}</td></tr>)}</tbody></table>
            {stats.edge !== null && stats.inner !== null && <p className="note">
              Kenar ağaçlarda ortalama {stats.edge.toFixed(1).replace('.', ',')}, iç ağaçlarda {stats.inner.toFixed(1).replace('.', ',')}.
              {stats.edge > 1.5 * stats.inner && stats.edge >= 1 ? ' Yoğunluk kenarda: önce bahçe sınırını ve çit bitkilerini kontrol edin.' : ''}</p>}
          </div>}
          {!sel && <p className="muted">Ayrıntı ve tarama için bir ağaca dokunun.</p>}
          <button className="btn ghost danger sm" style={{ justifySelf: 'start' }} onClick={delOrchard}>Bu bahçeyi sil</button>
        </div>
      </div>}
    </>
  )
}
