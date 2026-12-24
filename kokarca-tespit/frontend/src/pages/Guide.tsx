import { useState } from 'react'
import { Link } from 'react-router-dom'
import { FAQ, TOPICS } from '../guide'
import { isApp } from '../lib/device'

const low = (s: string) => s.toLocaleLowerCase('tr')
export default function Guide() {
  const [q, setQ] = useState('')
  const hit = (...t: string[]) => !q.trim() || low(t.join(' ')).includes(low(q.trim()))
  const topics = TOPICS.map(t => ({ ...t, steps: t.steps.filter(s => isApp ? !s.web : !s.app) })).filter(t => hit(t.title, t.lead, t.tip ?? '', ...t.steps.map(s => s.t)))
  const faq = FAQ.filter(f => hit(f.q, f.a))
  return (
    <>
      <h1>Nasıl kullanılır</h1>
      <p className="lead">Yapmak istediğiniz işi seçin; adımlar açılır.</p>
      <input type="text" className="search" placeholder="Ara: yedek, tuzak, bulanık…" aria-label="Kılavuzda ara" value={q} onChange={e => setQ(e.target.value)} />
      {topics.length > 0 && <div className="guide">{topics.map((t, i) => <details className="card" key={t.id + (q ? 'a' : '')} open={!!q.trim() || i === 0}>
        <summary><span aria-hidden>{t.icon}</span><span><b>{t.title}</b><span className="note">{t.lead}</span></span></summary>
        <ol>{t.steps.map(s => <li key={s.t}>{s.t}</li>)}</ol>
        {t.tip && <p className="note">{t.tip}</p>}
        {t.to && <Link className="btn ghost sm" to={t.to}>Sayfayı aç</Link>}
      </details>)}</div>}
      {faq.length > 0 && <><h2 style={{ marginTop: '1.5rem' }}>Sık sorulanlar</h2>
        <div className="guide">{faq.map(f => <details className="card" key={f.q + (q ? 'a' : '')} open={!!q.trim()}><summary><b>{f.q}</b></summary><p style={{ marginBottom: 0 }}>{f.a}</p></details>)}</div></>}
      {!topics.length && !faq.length && <p className="muted">"{q}" için sonuç yok. Daha kısa bir sözcük deneyin.</p>}
    </>
  )
}
