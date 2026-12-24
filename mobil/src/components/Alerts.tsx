import { useEffect, useState } from 'react'
import { api, type AlertItem } from '../api'

/** Risk yükselince gösterilen uyarı kutusu. "Gördüm" denen uyarı bu tarayıcıda bir daha çıkmaz. */
const SEEN = 'kokarca-uyari-gorulen'
const load = (): string[] => { try { return JSON.parse(localStorage.getItem(SEEN) ?? '[]') } catch { return [] } }

export default function Alerts() {
  const [items, setItems] = useState<AlertItem[]>([])
  const [seen, setSeen] = useState<string[]>(load)
  useEffect(() => { api.alerts().then(r => setItems(r.alerts)).catch(() => {}) }, [])
  const open = items.filter(a => !seen.includes(a.key))
  if (!open.length) return null
  function dismiss() {
    const s = [...seen, ...open.map(a => a.key)].slice(-300)
    localStorage.setItem(SEEN, JSON.stringify(s)); setSeen(s)
  }
  return (
    <div className={`alert slim ${open[0].level}`} role="status">
      {open.length === 1 ? <div><b>{open[0].title}</b>{open[0].simulated && <span className="sim">simüle veri</span>}<span className="note">{open[0].text}</span></div>
        : <details><summary><b>{open.length} yeni uyarı</b><span>{open[0].title}{open[0].simulated && <span className="sim">simüle veri</span>}</span></summary>
          {open.map(a => <div key={a.key}><b>{a.title}</b>{a.simulated && <span className="sim">simüle veri</span>}<span className="note">{a.text}</span></div>)}</details>}
      <button className="btn ghost sm" onClick={dismiss}>Gördüm</button>
    </div>
  )
}
