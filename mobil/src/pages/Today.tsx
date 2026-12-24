import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type EventRow, type OrchardRow, type ScanRow } from '../api'
import { getCrop } from '../lib/crops'
import { locale, t } from '../lib/i18n'
import { length, walk } from '../lib/route'
import { getPlace, setPlace } from '../lib/prefs'
import { ago, daysSince, stage, trapWeek, treeName, treesToCheck, type Season } from '../lib/plan'

export default function Today() {
  const [list, setList] = useState<OrchardRow[] | null>(null)
  const [oid, setOid] = useState(Number(localStorage.getItem('kokarca.seciliBahce')) || 0)
  const [data, setData] = useState<{ id: number; scans: ScanRow[]; events: EventRow[] } | null>(null)
  const [season, setSeason] = useState<Season | null>(null)
  const [place, setP] = useState(getPlace())
  const [risk, setRisk] = useState<{ risk: number; label: string } | null>(null)
  const [err, setErr] = useState('')
  const o = list?.find(x => x.id === oid) ?? list?.[0]

  useEffect(() => {
    api.orchards().then(setList).catch(e => { setErr((e as Error).message); setList([]) })
    api.season().then(setSeason).catch(() => {})
  }, [])
  useEffect(() => {
    if (!o) return
    Promise.all([api.orchard(o.id), api.events(o.id)]).then(([d, events]) => setData({ id: o.id, scans: d.scans, events })).catch(e => setErr((e as Error).message))
  }, [o])

  const cur = data && o && data.id === o.id ? data : null
  const st = useMemo(() => season && stage(season, place), [season, place])
  const week = cur ? trapWeek(cur.events) : null
  const picks = useMemo(() => o && cur ? treesToCheck(o, cur.scans) : [], [o, cur])
  const tour = useMemo(() => walk(picks), [picks])
  const [route, setRoute] = useState(localStorage.getItem('kokarca.rota') === '1')
  const lastTrap = cur?.events.filter(e => e.kind === 'tuzak').at(-1)
  const lastScan = cur?.scans.reduce((m, s) => s.created > m ? s.created : m, '')

  useEffect(() => {
    setRisk(null)
    if (st && week !== null) api.fuzzy(week, st.gen, st.t7).then(setRisk).catch(() => {})
  }, [st, week])

  if (!list) return <p><span className="spinner" /> {t('Yükleniyor…', 'Loading…')}</p>
  return (
    <>
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: '1rem' }}>
        <div><h1>{t('Bugün', 'Today')}</h1><span className="muted">{new Date().toLocaleDateString(locale(), { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</span></div>
        <div className="row">
          {season && <label className="chk">{t('Yer', 'Place')} <select value={place} onChange={e => { setP(e.target.value); setPlace(e.target.value) }}>
            {season.places.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}
          {list.length > 1 && <label className="chk">{t('Bahçe', 'Orchard')} <select value={o?.id} onChange={e => { setOid(+e.target.value); localStorage.setItem('kokarca.seciliBahce', e.target.value) }}>
            {list.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>}
        </div>
      </div>
      {err && <div className="alert yüksek" style={{ marginBottom: '1rem' }}>{t('Hata', 'Error')}: {err}</div>}

      <div className="grid g4" style={{ marginBottom: '1rem' }}>
        <div className="card stat"><span className="v">{risk ? <span className={`badge b-${risk.label}`} style={{ fontSize: '1.1rem' }}>{t(risk.label, ({ 'düşük': 'low', orta: 'medium', 'yüksek': 'high' } as Record<string, string>)[risk.label] ?? risk.label)} · {Math.round(risk.risk)}</span> : '—'}</span>
          <span className="l">{risk ? t(`Risk puanı (son 7 günde tuzakta ${week} kokarca)`, `Risk score (${week} in traps, last 7 days)`) : <>{t('Risk için', 'For the risk score')} <Link to="/gunluk?tur=tuzak">{t('tuzak sayısını yazın', 'enter the trap count')}</Link></>}</span></div>
        <div className="card stat"><span className="v" style={{ fontSize: '1.15rem' }}>{st?.text ?? '—'}</span><span className="l">{t('Böceğin bu tarihteki olağan evresi', 'Usual stage of the insect on this date')}</span></div>
        <div className="card stat"><span className="v">{lastScan ? ago(daysSince(lastScan)) : '—'}</span><span className="l">{lastScan ? t('Son ağaç taraması', 'Last tree scan') : t('Henüz tarama yok', 'No scan yet')}</span></div>
        <div className="card stat"><span className="v">{lastTrap ? ago(daysSince(lastTrap.date)) : '—'}</span><span className="l">{lastTrap ? t('Son tuzak kontrolü', 'Last trap check') : t('Tuzak kontrolü yazılmadı', 'No trap check yet')}</span></div>
      </div>

      <div className="split">
        <div className="card">
          <h2>{st?.winter ? t('Sezon açılınca bakılacak ağaçlar', 'Trees to check when the season opens') : t('Bugün hangi ağaca bakayım?', 'Which tree should I check today?')}</h2>
          {!o ? <><p className="muted">{t('Önce bahçenizi ekleyin; taramalarınıza göre öneri burada çıkar.', 'Add your orchard first; suggestions based on your scans appear here.')}</p><Link className="btn" to="/bahce">{t('Bahçemi ekle', 'Add my orchard')}</Link></>
            : !cur ? <p><span className="spinner" /></p>
              : picks.length === 0 ? <p className="muted">{t('Şu an öncelikli ağaç yok: taranan ağaçlarda kokarca az ve taramalar yeni.', 'No priority trees: counts are low and scans are recent.')}</p>
                : <><ol className="todo">{(route ? tour.order : picks).map(p => <li key={`${p.r}-${p.c}`}><div><b>{treeName(p.r, p.c)}</b><span className="note">{p.reason}</span></div>
                  <Link className="btn ghost" to={`/agac-tara?bahce=${o.id}&sira=${p.r + 1}&agac=${p.c + 1}`}>{t('Tara', 'Scan')}</Link></li>)}</ol>
                  {picks.length > 2 && <label className="chk"><input type="checkbox" checked={route} onChange={e => { setRoute(e.target.checked); localStorage.setItem('kokarca.rota', e.target.checked ? '1' : '0') }} />🗺️ {t('En kısa yürüyüş sırası', 'Shortest walking order')} <span className="note">{t(`(yaklaşık ${Math.round(tour.length)} ağaç arası; öncelik sırasıyla ${Math.round(length(picks))})`, `(about ${Math.round(tour.length)} tree gaps; ${Math.round(length(picks))} in priority order)`)}</span></label>}</>}
          {o && <p className="note">{t(`"${o.name}" kayıtlarına göre seçildi. İlaçlama önerisi değildir.`, `Chosen from the records of "${o.name}". Not spraying advice.`)}</p>}
        </div>
        <div className="grid">
          <div className="card grid">
            <h2 style={{ margin: 0 }}>{t('Hızlı işlem', 'Quick actions')}</h2>
            <div className="quick">
              <Link to="/tespit"><span aria-hidden>📷</span>{t('Fotoğrafta say', 'Count in a photo')}</Link>
              <Link to="/canli"><span aria-hidden>📹</span>{t('Canlı tarama', 'Live scan')}</Link>
              <Link to="/gunluk?tur=tuzak"><span aria-hidden>🪤</span>{t('Tuzak sayısı yaz', 'Enter trap count')}</Link>
              <Link to="/haftalik"><span aria-hidden>📨</span>{t('Haftalık rapor', 'Weekly report')}</Link>
            </div>
          </div>
          {st && <div className="card"><h2>{t('Bu dönemde ne yapmalı?', 'What to do now')}</h2><p style={{ margin: 0 }}>{st.tip}{!st.winter && <> <b>{getCrop().name}:</b> {getCrop().look}</>}</p>
            <p className="note">{t(`${st.place.name} için ${season!.years[0]}–${season!.years.at(-1)} gerçek hava verisinin bugüne denk gelen ortalaması kullanıldı; bugünün hava durumu değildir.`, `Average of real ${season!.years[0]}–${season!.years.at(-1)} weather for this date in ${st.place.name}; not today’s weather.`)}</p></div>}
        </div>
      </div>
    </>
  )
}
