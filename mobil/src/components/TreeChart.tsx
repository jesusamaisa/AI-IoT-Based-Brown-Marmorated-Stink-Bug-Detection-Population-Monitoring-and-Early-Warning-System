import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { EventRow } from '../api'
import { dayOf } from '../lib/plan'

const fmt = (t: unknown) => new Date(Number(t)).toLocaleDateString('tr-TR', { day: '2-digit', month: 'short' })
/** Sayının zaman içindeki değişimi; dikey çizgiler günlükteki mücadele günleridir. */
export default function TreeChart({ data, events, label, height = 190 }: { data: { t: number; v: number }[]; events: EventRow[]; label: string; height?: number }) {
  const marks = [...new Set(events.filter(e => e.kind === 'mücadele').map(e => dayOf(e.date)))]
  const all = [...data.map(d => d.t), ...marks], lo = Math.min(...all), hi = Math.max(...all), pad = Math.max(86400000, (hi - lo) * 0.04)
  return <ResponsiveContainer width="100%" height={height}>
    <LineChart data={data} margin={{ top: 16, right: 14, left: -18, bottom: 0 }}>
      <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" />
      <XAxis dataKey="t" type="number" scale="time" domain={[lo - pad, hi + pad]} tickFormatter={fmt} minTickGap={28} />
      <YAxis allowDecimals={false} domain={[0, 'auto']} />
      <Tooltip labelFormatter={l => new Date(Number(l)).toLocaleDateString('tr-TR')} formatter={v => [typeof v === 'number' ? (Number.isInteger(v) ? v : v.toFixed(1).replace('.', ',')) : String(v), label]} />
      {marks.map(m => <ReferenceLine key={m} x={m} stroke="var(--leaf)" strokeDasharray="4 3" label={{ value: 'mücadele', position: 'top', fontSize: 11, fill: 'var(--leaf)' }} />)}
      <Line isAnimationActive={false} dataKey="v" name={label} stroke="var(--halys)" strokeWidth={2.5} dot={{ r: 4 }} />
    </LineChart>
  </ResponsiveContainer>
}
