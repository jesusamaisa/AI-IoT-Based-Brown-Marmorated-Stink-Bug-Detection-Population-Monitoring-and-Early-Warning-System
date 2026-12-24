import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type EventRow, type OrchardRow, type ScanRow } from '../api'
import { toast } from '../components/Toast'
import { printPage, shareFile } from '../lib/device'
import { locale, t } from '../lib/i18n'
import { dayOf, treeName } from '../lib/plan'
import { change, fmt, weekly, weeklyText } from '../lib/weekly'

export default function Weekly() {
  const [list, setList] = useState<OrchardRow[] | null>(null), [err, setErr] = useState('')
  const [oid, setOid] = useState(Number(localStorage.getItem('kokarca.seciliBahce')) || 0)
  const [d, setD] = useState<{ id: number; scans: ScanRow[]; events: EventRow[] } | null>(null)
  const o = list?.find(x => x.id === oid) ?? list?.[0]
  useEffect(() => { api.orchards().then(setList).catch(e => { setErr((e as Error).message); setList([]) }) }, [])
  useEffect(() => { if (o) Promise.all([api.orchard(o.id), api.events(o.id)]).then(([a, events]) => setD({ id: o.id, scans: a.scans, events })).catch(e => setErr((e as Error).message)) }, [o])
  const w = useMemo(() => o && d?.id === o.id ? weekly(o, d.scans, d.events) : null, [o, d])
  if (!list) return <p><span className="spinner" /></p>
  const day = (x: Date | string) => new Date(typeof x === 'string' ? dayOf(x) : x).toLocaleDateString(locale(), { day: 'numeric', month: 'long' })
  return <>
    <h1>{t('Haftalık rapor', 'Weekly report')}</h1>
    {err && <div className="alert yüksek">{err}</div>}
    {!o ? <div className="card"><p className="muted">{t('Rapor için önce bir bahçe ekleyin.', 'Add an orchard first.')}</p><Link className="btn" to="/bahce">{t('Bahçemi ekle', 'Add my orchard')}</Link></div> : !w ? <span className="spinner" /> : <>
      <div className="row noprint" style={{ marginBottom: '1rem' }}>
        {list.length > 1 && <select value={o.id} aria-label={t('Bahçe', 'Orchard')} onChange={e => setOid(+e.target.value)}>{list.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select>}
        <button className="btn" onClick={() => void printPage()}>{t('Yazdır ya da PDF yap', 'Print or save as PDF')}</button>
        <button className="btn ghost" onClick={() => shareFile('haftalik_rapor.txt', new Blob([weeklyText(o.name, w)], { type: 'text/plain' }), weeklyText(o.name, w)).then(r => { if (r === 'indirildi') toast(t('Dosya indirildi', 'File downloaded')) }).catch(e => toast((e as Error).message))}>{t('Paylaş', 'Share')}</button></div>
      <article className="card report"><h2>{o.name}: {day(w.from)} – {day(w.to)}</h2>
        <div className="grid g4">
          <div className="stat"><span className="v">{w.now.trees}</span><span className="l">{t('taranan ağaç', 'trees scanned')} ({change(w.now.trees, w.before.trees)})</span></div>
          <div className="stat"><span className="v">{fmt(w.now.mean)}</span><span className="l">{t('ağaç başına kokarca', 'stink bugs per tree')} ({change(w.now.mean, w.before.mean)})</span></div>
          <div className="stat"><span className="v">{fmt(w.now.trap)}</span><span className="l">{t('tuzaklarda yeni kokarca', 'new in traps')} ({change(w.now.trap, w.before.trap)})</span></div>
          <div className="stat"><span className="v">{w.now.eggs}</span><span className="l">{t('yumurta görülen ağaç', 'trees with eggs')}</span></div></div>
        <h2 style={{ marginTop: '1.2rem' }}>{t('En yoğun ağaçlar', 'Worst trees')}</h2>
        {w.now.top.length ? <ul>{w.now.top.map(s => <li key={s.id}>{treeName(s.row, s.col)}: {s.halys}</li>)}</ul> : <p className="muted">{t('Bu hafta taranan ağaçlarda kokarca kaydı yok.', 'No stink bugs recorded this week.')}</p>}
        <h2>{t('Yapılanlar', 'Actions')}</h2>
        {w.now.acts.length ? <ul>{w.now.acts.map(e => <li key={e.id}>{day(e.date)}: {e.note}</li>)}</ul> : <p className="muted">{t('Günlüğe mücadele ya da gözlem yazılmadı.', 'No actions or notes in the journal.')}</p>}
        <h2>{t('Gelecek hafta bakılacak ağaçlar', 'Trees for next week')}</h2>
        {w.next.length ? <ul>{w.next.map(p => <li key={`${p.r}-${p.c}`}>{treeName(p.r, p.c)}: {p.reason}</li>)}</ul> : <p className="muted">{t('Öncelikli ağaç yok.', 'No priority trees.')}</p>}
        <p className="note">{t('Yalnızca sizin kayıtlarınızdan hesaplanır. Az ağaç tarandıysa haftalar arasındaki fark rastlantı olabilir. İlaçlama önerisi değildir.', 'Computed from your records only. With few trees, differences can be chance. This is not spraying advice.')}</p></article></>}
  </>
}
