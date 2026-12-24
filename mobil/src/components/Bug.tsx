import { useId, useMemo } from 'react'

/** Özgün, stilize, yukarıdan görünüşlü böcek çizimleri (SVG + SMIL animasyon).
 *  Bacaklar üçlü (tripod) yürüyüşle, antenler hafifçe sallanır; arı kanatlarını çırpar. */
export type BugSpec = {
  shape: 'shield' | 'slim' | 'long' | 'wasp' | 'round'
  body: string; dark: string; light: string
  pattern?: 'marbled' | 'plain' | 'speckled' | 'dots' | 'spots7'
  antennaBands?: boolean        // H. halys: antenlerde beyaz bantlar
  edgeChecker?: boolean         // karın kenarında açık-koyu dama deseni (connexivum)
  thickAntenna?: boolean        // Gonocerus: kalın, kırmızımsı antenler
}

const rng = (seed: number) => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646 }

const SHAPES: Record<string, string> = {
  shield: 'M -18 -62 L 18 -62 L 48 -36 L 45 -28 C 47 10, 42 52, 0 86 C -42 52, -47 10, -45 -28 L -48 -36 Z',
  slim: 'M -16 -62 L 16 -62 L 38 -40 L 37 -30 C 39 12, 36 58, 0 90 C -36 58, -39 12, -37 -30 L -38 -40 Z',
  long: 'M -13 -60 L 13 -60 L 26 -40 C 29 10, 25 62, 0 96 C -25 62, -29 10, -26 -40 Z',
  round: 'M 0 -58 C 40 -58, 52 -20, 50 12 C 48 56, 22 80, 0 80 C -22 80, -48 56, -50 12 C -52 -20, -40 -58, 0 -58 Z',
}

function Leg({ d, ox, oy, phase, dur, color, w }: { d: string; ox: number; oy: number; phase: number; dur: number; color: string; w: number }) {
  const a = 13
  const vals = phase ? `${a} ${ox} ${oy}; ${-a} ${ox} ${oy}; ${a} ${ox} ${oy}` : `${-a} ${ox} ${oy}; ${a} ${ox} ${oy}; ${-a} ${ox} ${oy}`
  return (
    <path d={d} stroke={color} strokeWidth={w} fill="none" strokeLinecap="round" strokeLinejoin="round">
      {dur > 0 && <animateTransform attributeName="transform" type="rotate" values={vals} dur={`${dur}s`} repeatCount="indefinite" />}
    </path>
  )
}

export default function Bug({ spec, size = 140, walk = 0.6, title }: { spec: BugSpec; size?: number; walk?: number; title?: string }) {
  const id = useId().replace(/:/g, '')
  const spots = useMemo(() => {
    const r = rng(7 + spec.body.length * 13)
    return Array.from({ length: spec.pattern === 'speckled' ? 70 : 46 }, () => ({
      x: -46 + r() * 92, y: -60 + r() * 140, r: spec.pattern === 'speckled' ? 1 + r() * 1.6 : 2 + r() * 5, light: r() > 0.55,
    }))
  }, [spec.pattern, spec.body])

  if (spec.shape === 'wasp') return <Wasp size={size} spec={spec} title={title} />

  const legW = spec.shape === 'long' ? 3.2 : 4
  const ys = [-12, 10, 32]
  const sx = spec.shape === 'long' ? 24 : spec.shape === 'slim' ? 34 : 40
  const legs = [
    { side: -1, i: 0, d: (s: number) => `M ${s * sx} ${ys[0]} L ${s * (sx + 30)} ${ys[0] - 22} L ${s * (sx + 40)} ${ys[0] - 54}` },
    { side: -1, i: 1, d: (s: number) => `M ${s * sx} ${ys[1]} L ${s * (sx + 36)} ${ys[1] + 2} L ${s * (sx + 52)} ${ys[1] + 22}` },
    { side: -1, i: 2, d: (s: number) => `M ${s * (sx - 4)} ${ys[2]} L ${s * (sx + 26)} ${ys[2] + 26} L ${s * (sx + 32)} ${ys[2] + 60}` },
  ]
  // tripod yürüyüş: sol ön + sağ orta + sol arka bir grup
  const phaseOf = (side: number, i: number) => ((side < 0 ? i % 2 : (i + 1) % 2) as number)
  const antDur = walk > 0 ? walk * 3.2 : 0
  const ant = (s: number) => spec.thickAntenna
    ? `M ${s * 6} -78 L ${s * 20} -104 L ${s * 30} -132 L ${s * 34} -160`
    : `M ${s * 6} -78 L ${s * 18} -100 L ${s * 30} -122 L ${s * 34} -146 L ${s * 40} -166`

  return (
    <svg viewBox="-110 -175 220 285" width={size} height={size * 285 / 220} role="img" aria-label={title}>
      {title && <title>{title}</title>}
      <defs>
        <clipPath id={`c${id}`}><path d={SHAPES[spec.shape]} /></clipPath>
        <radialGradient id={`g${id}`} cx="40%" cy="30%" r="80%">
          <stop offset="0%" stopColor={spec.light} stopOpacity="0.55" />
          <stop offset="60%" stopColor={spec.body} stopOpacity="0" />
        </radialGradient>
      </defs>
      {/* bacaklar */}
      {[-1, 1].map(s => legs.map(l => (
        <Leg key={`${s}${l.i}`} d={l.d(s)} ox={s * (l.i === 2 ? sx - 4 : sx)} oy={ys[l.i]} phase={phaseOf(s, l.i)}
          dur={walk} color={spec.dark} w={legW} />)))}
      {/* antenler */}
      {[-1, 1].map(s => (
        <g key={`a${s}`}>
          <path d={ant(s)} stroke={spec.thickAntenna ? '#8a3b1d' : spec.dark} strokeWidth={spec.thickAntenna ? 5 : 3} fill="none" strokeLinecap="round" strokeLinejoin="round" />
          {spec.antennaBands && <>
            <circle cx={s * 30} cy={-122} r={3.2} fill="#f4efe6" />
            <circle cx={s * 37} cy={-156} r={3} fill="#f4efe6" />
          </>}
          {spec.thickAntenna && <path d={`M ${s * 30} -132 L ${s * 34} -160`} stroke="#2b1a12" strokeWidth={6} strokeLinecap="round" />}
          {antDur > 0 && <animateTransform attributeName="transform" type="rotate" values={`0 0 -78; ${s * 5} 0 -78; 0 0 -78`} dur={`${antDur}s`} repeatCount="indefinite" />}
        </g>))}
      {/* gövde */}
      <path d={SHAPES[spec.shape]} fill={spec.body} stroke={spec.dark} strokeWidth={2.5} />
      <g clipPath={`url(#c${id})`}>
        {(spec.pattern === 'marbled' || spec.pattern === 'speckled') && spots.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r={p.r} fill={p.light ? spec.light : spec.dark} opacity={spec.pattern === 'speckled' ? 0.75 : 0.45} />))}
        {spec.pattern === 'spots7' && [[-22, 0], [22, 0], [-18, 38], [18, 38], [0, -20], [-30, -26], [30, -26]].map(([x, y], i) =>
          <circle key={i} cx={x} cy={y} r={9} fill="#1b1b1b" />)}
        {spec.edgeChecker && [-6, 8, 22, 36, 50].map(y => [-1, 1].map(s => (
          <rect key={`${y}${s}`} x={s < 0 ? -50 : 40} y={y} width={10} height={7} fill={spec.light} opacity={0.9} />)))}
        {/* skutellum ve zar kısım */}
        {spec.shape !== 'round' && <path d={spec.shape === 'long' ? 'M -16 -36 L 16 -36 L 0 18 Z' : 'M -28 -32 L 28 -32 L 0 44 Z'} fill={spec.dark} opacity={0.18} />}
        {spec.shape !== 'round' && <path d={spec.shape === 'long' ? 'M -20 50 Q 0 104 20 50' : 'M -28 54 Q 0 100 28 54'} fill={spec.dark} opacity={0.35} />}
        {spec.shape === 'round' && <path d="M 0 -38 L 0 80" stroke="#1b1b1b" strokeWidth={2.5} />}
        <path d={SHAPES[spec.shape]} fill={`url(#g${id})`} />
      </g>
      {spec.pattern === 'dots' && [-14, 0, 14].map(x => <circle key={x} cx={x} cy={-28} r={2.6} fill="#f7f4ea" />)}
      {/* baş ve gözler */}
      <path d={spec.shape === 'round' ? 'M -16 -56 C -16 -74, 16 -74, 16 -56 Z' : 'M -12 -62 L 12 -62 L 9 -82 L -9 -82 Z'}
        fill={spec.shape === 'round' ? '#1b1b1b' : spec.body} stroke={spec.dark} strokeWidth={2} />
      <circle cx={-10} cy={-70} r={3.6} fill="#5a1a14" />
      <circle cx={10} cy={-70} r={3.6} fill="#5a1a14" />
      {spec.shape === 'round' && <><circle cx={-8} cy={-62} r={3} fill="#fff" /><circle cx={8} cy={-62} r={3} fill="#fff" /></>}
    </svg>
  )
}

function Wasp({ size, spec, title }: { size: number; spec: BugSpec; title?: string }) {
  return (
    <svg viewBox="-110 -175 220 285" width={size} height={size * 285 / 220} role="img" aria-label={title}>
      {title && <title>{title}</title>}
      {/* kanatlar */}
      {[-1, 1].map(s => (
        <ellipse key={s} cx={s * 42} cy={-6} rx={44} ry={16} fill="#cfe8ff" fillOpacity={0.55} stroke="#7aa9d6" strokeWidth={1.5}
          transform={`rotate(${s * 28} ${s * 6} -30)`}>
          <animateTransform attributeName="transform" type="rotate" values={`${s * 28} ${s * 6} -30; ${s * 58} ${s * 6} -30; ${s * 28} ${s * 6} -30`} dur="0.14s" repeatCount="indefinite" />
        </ellipse>))}
      {/* bacaklar */}
      {[-1, 1].map(s => [[-34, -50], [-22, -10], [-10, 30]].map(([y, ey], i) => (
        <path key={`${s}${i}`} d={`M ${s * 8} ${y} L ${s * 36} ${y + 14} L ${s * 44} ${ey + 30}`} stroke={spec.dark} strokeWidth={2.5} fill="none" strokeLinecap="round">
          <animateTransform attributeName="transform" type="rotate" values={`${(i + (s > 0 ? 1 : 0)) % 2 ? 10 : -10} ${s * 8} ${y}; ${(i + (s > 0 ? 1 : 0)) % 2 ? -10 : 10} ${s * 8} ${y}; ${(i + (s > 0 ? 1 : 0)) % 2 ? 10 : -10} ${s * 8} ${y}`} dur="0.5s" repeatCount="indefinite" />
        </path>)))}
      {/* dirsekli antenler */}
      {[-1, 1].map(s => (
        <path key={`a${s}`} d={`M ${s * 6} -84 L ${s * 10} -118 L ${s * 34} -140`} stroke={spec.dark} strokeWidth={3} fill="none" strokeLinecap="round">
          <animateTransform attributeName="transform" type="rotate" values={`0 0 -84; ${s * 8} 0 -84; 0 0 -84`} dur="1.4s" repeatCount="indefinite" />
        </path>))}
      <ellipse cx={0} cy={-72} rx={15} ry={13} fill={spec.body} />
      <ellipse cx={0} cy={-36} rx={18} ry={24} fill={spec.body} />
      <ellipse cx={0} cy={22} rx={22} ry={34} fill={spec.body} />
      <ellipse cx={-6} cy={-40} rx={5} ry={10} fill={spec.light} opacity={0.35} />
      <circle cx={-8} cy={-74} r={3.5} fill="#7a2a1a" /><circle cx={8} cy={-74} r={3.5} fill="#7a2a1a" />
    </svg>
  )
}
