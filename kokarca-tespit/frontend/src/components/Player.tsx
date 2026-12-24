import { useEffect, useState } from 'react'
import { t } from '../lib/i18n'

/** Kareleri sırayla oynatır; sürgüyle istenen güne gidilir. */
export default function Player({ frames, alt }: { frames: { url: string; label: string }[]; alt: string }) {
  const [i, setI] = useState(0), [play, setPlay] = useState(false)
  useEffect(() => { for (const f of frames) new Image().src = f.url }, [frames])
  useEffect(() => {
    if (!play) return
    const h = setInterval(() => setI(x => { if (x + 1 >= frames.length) { setPlay(false); return x } return x + 1 }), 280)
    return () => clearInterval(h)
  }, [play, frames.length])
  const f = frames[Math.min(i, frames.length - 1)]
  if (!f) return null
  return <div><img className="result-img" src={f.url} alt={`${alt}: ${f.label}`} />
    <div className="row" style={{ marginTop: '.5rem', flexWrap: 'nowrap' }}>
      <button className="btn" onClick={() => { if (!play && i + 1 >= frames.length) setI(0); setPlay(!play) }}>{play ? t('Durdur', 'Pause') : t('Oynat', 'Play')}</button>
      <input type="range" style={{ flex: 1, minWidth: 0 }} min={0} max={frames.length - 1} value={i} aria-label={t('Kare', 'Frame')} onChange={e => { setPlay(false); setI(+e.target.value) }} /></div>
    <p className="note" style={{ marginBottom: 0 }}>{f.label}</p></div>
}
