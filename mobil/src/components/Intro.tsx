import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

const KEY = 'kokarca.tanitim'
let open: (() => void) | null = null
export const showIntro = () => open?.()
const SLIDES = [
  { icon: '🌰', t: 'Kokarcayı erken bulun', d: 'Kahverengi kokarca fındığın içini bozar ve zarar çoğu zaman kırınca fark edilir. Bu uygulama böceği tuzakta ve dalda sayar.' },
  { icon: '📷', t: 'Fotoğraf ya da video çekin', d: 'Tuzağın fotoğrafını çekin ya da dalı 30–60 cm\'den yavaşça gezin. Sayım telefonun içinde, internetsiz de yapılır.' },
  { icon: '🧭', t: 'Bahçenizi izleyin', d: 'Her ağacın sayısını kaydedin. Bugün sayfası hangi ağaca bakmanız gerektiğini söyler.' },
  { icon: '⚠️', t: 'Karar sizin ve uzmanın', d: 'Sayılar yapay zekâ tahminidir ve gerçek bahçede henüz ölçülmedi. Uygulama ilaç önermez; tarım müdürlüğüne danışın.' },
]
/** İlk açılışta bir kez gösterilen tanıtım */
export default function Intro() {
  const [on, setOn] = useState(!localStorage.getItem(KEY)), [i, setI] = useState(0), nav = useNavigate(), x0 = useRef(0)
  useEffect(() => { open = () => { setI(0); setOn(true) }; return () => { open = null } }, [])
  if (!on) return null
  const close = (to?: string) => { localStorage.setItem(KEY, '1'); setOn(false); if (to) nav(to) }
  const s = SLIDES[i], end = i === SLIDES.length - 1
  return <div className="intro" role="dialog" aria-modal="true" aria-label="Tanıtım" onTouchStart={e => { x0.current = e.touches[0].clientX }}
    onTouchEnd={e => { const d = e.changedTouches[0].clientX - x0.current; if (d < -50 && !end) setI(i + 1); if (d > 50 && i) setI(i - 1) }}>
    <button className="skip" onClick={() => close()}>Geç</button>
    <div className="slide" key={i}><span aria-hidden>{s.icon}</span><h1>{s.t}</h1><p>{s.d}</p></div>
    <div className="dots" aria-label={`${i + 1} / ${SLIDES.length}`}>{SLIDES.map((_, k) => <i key={k} className={k === i ? 'on' : ''} />)}</div>
    {end ? <div className="grid"><button className="btn" onClick={() => close('/bahce')}>Bahçemi ekle</button><button className="btn ghost" onClick={() => close()}>Önce uygulamaya bakayım</button></div>
      : <button className="btn" onClick={() => setI(i + 1)}>İleri</button>}
  </div>
}
