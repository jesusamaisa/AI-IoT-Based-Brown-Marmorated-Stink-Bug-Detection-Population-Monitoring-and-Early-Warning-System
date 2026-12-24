import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type EventKind, type EventRow, type OrchardRow, type ScanRow } from '../api'
import { toast } from '../components/Toast'
import SeasonCompare from '../components/SeasonCompare'
import TreeChart from '../components/TreeChart'
import { dayOf, effect, EFFECT_DAYS, isoDay, treeName } from '../lib/plan'

export const KINDS: { id: EventKind; label: string; hint: string }[] = [
  { id: 'tuzak', label: 'Tuzak kontrolü', hint: 'Son kontrolden beri tuzakta kaç yeni kahverengi kokarca var?' },
  { id: 'mücadele', label: 'Mücadele', hint: 'Ne yapıldı? Ör. elle toplama, tuzak yenileme, uzman önerisiyle ilaçlama' },
  { id: 'gözlem', label: 'Gözlem', hint: 'Ör. kenar ağaçlarda yumurta gördüm' },
]
const num = (n: number) => n.toFixed(1).replace('.', ',')

export default function Journal() {
  const [params, setParams] = useSearchParams()
  const [list, setList] = useState<OrchardRow[] | null>(null)
  const [scans, setScans] = useState<ScanRow[]>([])
  const [events, setEvents] = useState<EventRow[]>([])
  const [err, setErr] = useState('')
  const [kind, setKind] = useState<EventKind>(KINDS.find(k => k.id === params.get('tur'))?.id ?? 'tuzak')
  const [date, setDate] = useState(isoDay())
  const [count, setCount] = useState('')
  const [tree, setTree] = useState({ on: false, r: 1, c: 1 })
  const [note, setNote] = useState('')
  const id = Number(params.get('id')) || list?.[0]?.id || 0
  const o = list?.find(x => x.id === id)

  useEffect(() => { api.orchards().then(setList).catch(e => { setErr((e as Error).message); setList([]) }) }, [])
  const load = useCallback(() => {
    if (id) Promise.all([api.orchard(id), api.events(id)]).then(([d, e]) => { setScans(d.scans); setEvents(e) }).catch(e => setErr((e as Error).message))
  }, [id])
  useEffect(load, [load])

  async function add() {
    if (!o) return
    setErr('')
    try {
      await api.addEvent(o.id, { date, kind, row: tree.on ? tree.r - 1 : null, col: tree.on ? tree.c - 1 : null, count: kind === 'tuzak' ? Number(count) : null, note })
      setNote(''); setCount(''); load(); toast('Günlüğe yazıldı')
    } catch (e) { setErr((e as Error).message) }
  }
  async function del(e: EventRow) {
    if (!o) return
    try {
      await api.delEvent(o.id, e.id); load()
      toast('Kayıt silindi', async () => { await api.addEvent(o.id, { date: e.date, kind: e.kind, row: e.row, col: e.col, count: e.count, note: e.note }); load() })
    } catch (x) { setErr((x as Error).message) }
  }

  // Bahçe ortalaması: her tarama günü, o gün taranan ağaçların ortalaması
  const line = useMemo(() => {
    const m = new Map<number, number[]>()
    for (const s of scans) { const d = dayOf(s.created); m.set(d, [...(m.get(d) ?? []), s.halys]) }
    return [...m].sort((a, b) => a[0] - b[0]).map(([t, v]) => ({ t, v: v.reduce((x, y) => x + y, 0) / v.length }))
  }, [scans])
  const rows = useMemo(() => {
    const day = new Map<string, { n: number; halys: number }>()
    for (const s of scans) { const d = isoDay(new Date(s.created)), q = day.get(d) ?? { n: 0, halys: 0 }; day.set(d, { n: q.n + 1, halys: q.halys + s.halys }) }
    return [...events.map(e => ({ d: e.date, e, s: null })), ...[...day].map(([d, s]) => ({ d, e: null, s }))].sort((a, b) => b.d.localeCompare(a.d))
  }, [events, scans])

  if (!list) return <p><span className="spinner" /> Yükleniyor…</p>
  const bad = !date || date > isoDay() || (kind === 'tuzak' && (count === '' || +count < 0 || !Number.isInteger(+count))) || (kind !== 'tuzak' && !note.trim())
    || (tree.on && (!o || tree.r < 1 || tree.c < 1 || tree.r > o.rows || tree.c > o.cols))
  return (
    <>
      <h1>Bahçe günlüğü</h1>
      <p className="lead">Tuzak kontrolünü, yaptığınız mücadeleyi ve gözlemlerinizi yazın. Ağaç taramaları kendiliğinden eklenir.</p>
      {err && <div className="alert yüksek" style={{ marginBottom: '1rem' }}>Hata: {err}</div>}
      {!o ? <div className="card"><p className="muted">Günlük için önce bir bahçe ekleyin.</p><Link className="btn" to="/bahce">Bahçemi ekle</Link></div> : <>
        {list.length > 1 && <div className="row" style={{ marginBottom: '1rem' }}>
          {list.map(x => <button key={x.id} className={`btn ${x.id === id ? '' : 'ghost'}`} onClick={() => setParams({ id: String(x.id) })}>{x.name}</button>)}</div>}
        <div className="split">
          <div className="grid">
            <div className="card">
              <h2>Kokarca sayısı ve mücadele günleri</h2>
              {line.length < 2 ? <p className="muted">Grafik için en az iki farklı günde tarama gerekir.</p> : <TreeChart data={line} events={events} label="Taranan ağaç başına kokarca" height={230} />}
              {events.filter(e => e.kind === 'mücadele').map(e => { const f = effect(e, scans); return <p key={e.id} className="effect"><b>{new Date(dayOf(e.date)).toLocaleDateString('tr-TR')}</b>{' '}
                {f ? <>mücadelesinden önce ağaç başına {num(f.before)}, sonra {num(f.after)} kokarca <span className="note">(iki dönemde de taranan {f.n} ağaç)</span></>
                  : <span className="muted">mücadelesi: karşılaştırma için aynı ağaçları mücadeleden önceki ve sonraki {EFFECT_DAYS} gün içinde tarayın.</span>}</p> })}
              {events.some(e => e.kind === 'mücadele') && <p className="note">Bu karşılaştırma mücadelenin işe yaradığını tek başına kanıtlamaz; hava, mevsim ve tarama koşulları da sayıyı değiştirir.</p>}
            </div>
            <SeasonCompare scans={scans} events={events} />
            <div className="card">
              <h2>Kayıtlar</h2>
              {rows.length === 0 ? <p className="muted">Henüz kayıt yok.</p> : <ul className="log">{rows.map((r, i) => <li key={r.e ? `e${r.e.id}` : `s${i}`}>
                <time>{new Date(dayOf(r.d)).toLocaleDateString('tr-TR')}</time>
                {r.e ? <><div><span className={`tag k-${r.e.kind}`}>{KINDS.find(k => k.id === r.e!.kind)?.label}</span> {r.e.count !== null && <b>{r.e.count} yeni kokarca. </b>}
                  {r.e.row !== null && r.e.col !== null && `${treeName(r.e.row, r.e.col)}. `}{r.e.note}</div>
                  <button className="btn ghost sm" onClick={() => del(r.e!)}>Sil</button></>
                  : <div><span className="tag k-tarama">Tarama</span> {r.s!.n} ağaç tarandı, toplam {r.s!.halys} kokarca</div>}</li>)}</ul>}
            </div>
          </div>
          <div className="card grid">
            <h2 style={{ margin: 0 }}>Yeni kayıt</h2>
            <div className="chips">{KINDS.map(k => <button key={k.id} className={k.id === kind ? 'on' : ''} onClick={() => setKind(k.id)}>{k.label}</button>)}</div>
            <label>Tarih <input type="date" max={isoDay()} value={date} onChange={e => setDate(e.target.value)} /></label>
            {kind === 'tuzak' && <label>Yeni kokarca sayısı <input type="number" min={0} step={1} value={count} onChange={e => setCount(e.target.value)} style={{ width: '6rem' }} /></label>}
            <label className="chk"><input type="checkbox" checked={tree.on} onChange={e => setTree({ ...tree, on: e.target.checked })} />Belirli bir ağaç için</label>
            {tree.on && <div className="row"><label className="chk">Sıra <input type="number" min={1} max={o.rows} value={tree.r} onChange={e => setTree({ ...tree, r: +e.target.value })} style={{ width: '4.5rem' }} /></label>
              <label className="chk">Ağaç <input type="number" min={1} max={o.cols} value={tree.c} onChange={e => setTree({ ...tree, c: +e.target.value })} style={{ width: '4.5rem' }} /></label></div>}
            <textarea rows={3} maxLength={300} placeholder={KINDS.find(k => k.id === kind)!.hint} value={note} onChange={e => setNote(e.target.value)} aria-label="Not" />
            <button className="btn" disabled={bad} onClick={add}>Günlüğe yaz</button>
            <p className="note" style={{ margin: 0 }}>{kind === 'mücadele' ? 'Uygulama ilaç ya da doz önermez. İlaçlama kararı için il ya da ilçe tarım müdürlüğüne danışın.'
              : kind === 'tuzak' ? 'Son 7 günün tuzak sayısı "Bugün" sayfasındaki risk puanında kullanılır.' : 'Gözlemler yalnızca günlükte ve bahçe raporunda görünür.'}</p>
          </div>
        </div></>}
    </>
  )
}
