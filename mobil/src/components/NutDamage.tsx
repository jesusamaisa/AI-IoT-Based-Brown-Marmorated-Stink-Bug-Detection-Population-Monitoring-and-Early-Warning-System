import { useEffect, useState } from 'react'
import Bug, { type BugSpec } from './Bug'

export const STAGES = [
  { key: 'saglam', label: 'Sağlam iç', when: 'Kokarca yok', text: 'İç fındık kabuğu doldurur, zarı açık kahverengi, dokusu sert ve tatlıdır.' },
  { key: 'erken', label: 'Erken beslenme', when: 'Mayıs – Haziran', text: 'Kabuk henüz sertleşmeden hortumla beslenme meyveyi öldürür: iç gelişmez (boş fındık), meyve kararabilir (sarıkaramuk) ya da dökülür.' },
  { key: 'orta', label: 'Orta dönem', when: 'Temmuz', text: 'İç dolarken beslenme dokuyu bozar: iç küçük, buruşuk ya da şekilsiz kalır.' },
  { key: 'gec', label: 'Geç beslenme', when: 'Ağustos – hasat', text: 'Sertleşmiş kabuktan sokulan hortum içte kahverengi, süngerimsi lekeler bırakır. İç acılaşır. Zarar ancak kırımda fark edilir.' },
]

const SHELL = 'M150 34 C 208 40, 240 108, 232 162 C 224 218, 188 242, 150 242 C 112 242, 76 218, 68 162 C 60 108, 92 40, 150 34 Z'
const KERNEL = 'M150 72 C 190 78, 210 120, 205 160 C 200 200, 176 218, 150 218 C 124 218, 100 200, 95 160 C 90 120, 110 78, 150 72 Z'

export default function NutDamage({ bug, auto = true }: { bug: BugSpec; auto?: boolean }) {
  const [st, setSt] = useState(1)
  const [run, setRun] = useState(0)          // animasyonu yeniden başlatmak için
  const [play, setPlay] = useState(auto)
  useEffect(() => {
    if (!play) return
    const h = setInterval(() => { setSt(s => (s + 1) % STAGES.length); setRun(r => r + 1) }, 5200)
    return () => clearInterval(h)
  }, [play])
  const go = (i: number) => { setSt(i); setRun(r => r + 1); setPlay(false) }
  const s = STAGES[st]

  return (
    <div className="nutscene">
      <div className="nutstage" key={run}>
        <svg viewBox="0 0 420 260" className="nutsvg">
          {/* kupula (dış yaprak zarf) */}
          <path d="M150 30 C 120 20, 96 4, 84 -4 C 104 22, 98 30, 112 44 C 100 40, 86 44, 74 40 C 92 56, 110 52, 122 50 Z" fill="#7cae4a" opacity=".9" />
          <path d="M150 30 C 180 20, 204 4, 216 -4 C 196 22, 202 30, 188 44 C 200 40, 214 44, 226 40 C 208 56, 190 52, 178 50 Z" fill="#6b9c3e" opacity=".9" />
          {/* kabuk kesiti */}
          <path d={SHELL} fill="#fbf1de" stroke="#9a5c2a" strokeWidth={13} />
          <path d={SHELL} fill="none" stroke="#c98b4f" strokeWidth={4} opacity=".7" />
          {/* iç fındık */}
          <g className={`kernel st-${s.key}`}>
            <path d={KERNEL} className="kfill" stroke="#9c6431" strokeWidth={3} />
            <path d="M130 110 C 140 130, 132 150, 142 172 M168 104 C 160 128, 170 150, 160 176 M150 92 C 152 120, 146 150, 152 200" className="wrinkle" stroke="#8a5428" strokeWidth={2.4} fill="none" />
            {[[132, 128], [166, 150], [146, 182], [178, 118], [122, 168]].map(([x, y], i) => (
              <circle key={i} cx={x} cy={y} r={8 + (i % 3) * 3} className="spot" style={{ animationDelay: `${2 + i * 0.35}s` }} />))}
          </g>
          {/* hortum (stilet) */}
          {st > 0 && <path d="M300 120 Q 250 124 178 142" className="stylet" stroke="#3d2a1c" strokeWidth={3} fill="none" strokeLinecap="round" />}
          {st === 1 && <text x="150" y="160" textAnchor="middle" className="nutlabel" fill="#9a5c2a">boş</text>}
        </svg>
        {st > 0 && <div className="nutbug"><Bug spec={bug} size={96} walk={0} /></div>}
      </div>
      <div className="grid" style={{ alignContent: 'start' }}>
        <div className="chips">
          {STAGES.map((x, i) => <button key={x.key} className={i === st ? 'on' : ''} onClick={() => go(i)}>{x.label}</button>)}
          <button onClick={() => setPlay(p => !p)}>{play ? '⏸ Durdur' : '▶ Oynat'}</button>
        </div>
        <div>
          <div className="note">{s.when}</div>
          <h2 style={{ margin: '.1rem 0 .4rem' }}>{s.label}</h2>
          <p style={{ margin: 0 }}>{s.text}</p>
        </div>
      </div>
    </div>
  )
}
