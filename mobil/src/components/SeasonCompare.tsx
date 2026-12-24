import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { EventRow, ScanRow } from '../api'
import { dayOf } from '../lib/plan'

const MONTHS = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara']
/** Yılın rengi sabittir: başka yıl eklenince ya da çıkınca değişmez. */
const color = (y: number) => `var(--s${(y % 3) + 1})`
const f = (n: number) => n.toFixed(1).replace('.', ',')

/** Aynı ayların yıllara göre karşılaştırması: taranan ağaç başına kokarca ya da tuzak kontrolü başına yeni kokarca. */
export default function SeasonCompare({ scans, events }: { scans: ScanRow[]; events: EventRow[] }) {
  const [kind, setKind] = useState<'ağaç' | 'tuzak'>('ağaç')
  const { years, rows } = useMemo(() => {
    const src = kind === 'ağaç' ? scans.map(s => ({ d: s.created, v: s.halys })) : events.filter(e => e.kind === 'tuzak').map(e => ({ d: e.date, v: e.count ?? 0 }))
    const m = new Map<string, { t: number; n: number }>(), ys = new Set<number>()
    for (const x of src) { const d = new Date(dayOf(x.d)), k = `${d.getFullYear()}-${d.getMonth()}`, q = m.get(k) ?? { t: 0, n: 0 }; ys.add(d.getFullYear()); m.set(k, { t: q.t + x.v, n: q.n + 1 }) }
    const years = [...ys].sort().slice(-3)
    const rows = MONTHS.map((ay, i) => ({ ay, ...Object.fromEntries(years.map(y => { const q = m.get(`${y}-${i}`); return [y, q ? q.t / q.n : null] })) }) as { ay: string } & Record<number, number | null>)
      .filter(r => years.some(y => r[y] !== null))
    return { years, rows }
  }, [scans, events, kind])
  return <div className="card">
    <h2>Sezon karşılaştırması</h2>
    <div className="chips" style={{ marginBottom: '.6rem' }}>{(['ağaç', 'tuzak'] as const).map(k => <button key={k} className={k === kind ? 'on' : ''} aria-pressed={k === kind} onClick={() => setKind(k)}>{k === 'ağaç' ? 'Ağaç başına' : 'Tuzak kontrolü başına'}</button>)}</div>
    {years.length < 2 ? <p className="muted" style={{ margin: 0 }}>Karşılaştırma için en az iki farklı yılda kayıt gerekir.{years.length === 1 && ` Şu an yalnızca ${years[0]} var.`}</p> : <>
      <ResponsiveContainer width="100%" height={230}><BarChart data={rows} barGap={2} barCategoryGap="25%">
        <CartesianGrid vertical={false} stroke="var(--line)" /><XAxis dataKey="ay" tickLine={false} stroke="var(--muted)" /><YAxis width={34} tickLine={false} axisLine={false} stroke="var(--muted)" />
        <Tooltip formatter={v => f(Number(v))} contentStyle={{ background: 'var(--panel)', border: '1px solid var(--line)', color: 'var(--ink)' }} itemStyle={{ color: 'var(--ink)' }} cursor={{ fill: 'var(--line)', opacity: .4 }} />
        <Legend formatter={v => <span style={{ color: 'var(--ink)' }}>{v}</span>} />
        {years.map(y => <Bar key={y} dataKey={String(y)} name={String(y)} fill={color(y)} radius={[4, 4, 0, 0]} maxBarSize={26} isAnimationActive={false} />)}</BarChart></ResponsiveContainer>
      <details><summary>Sayılar</summary><table className="t"><thead><tr><th>Ay</th>{years.map(y => <th key={y}>{y}</th>)}</tr></thead>
        <tbody>{rows.map(r => <tr key={r.ay}><td>{r.ay}</td>{years.map(y => <td key={y}>{r[y] === null ? '—' : f(r[y]!)}</td>)}</tr>)}</tbody></table></details>
      <p className="note">Aylık ortalamadır. Yıllar arasında farklı ağaçlar tarandıysa ya da tarama sayısı azsa fark yanıltıcı olabilir.</p></>}
  </div>
}
