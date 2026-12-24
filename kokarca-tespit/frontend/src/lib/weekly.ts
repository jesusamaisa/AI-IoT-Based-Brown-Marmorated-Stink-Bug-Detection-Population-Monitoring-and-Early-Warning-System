/** Haftalık rapor: son 7 gün ile önceki 7 günün karşılaştırması. Yalnızca kayıtlardan hesaplanır. */
import type { EventRow, OrchardRow, ScanRow } from '../api'
import { t } from './i18n'
import { daysSince, treeName, treesToCheck, type Pick } from './plan'

export type Week = { trees: number; halys: number; eggs: number; mean: number | null; trap: number | null; acts: EventRow[]; top: ScanRow[] }
export type Weekly = { now: Week; before: Week; next: Pick[]; from: Date; to: Date }
function week(scans: ScanRow[], events: EventRow[], now: Date, back: number): Week {
  const inside = (d: string) => { const n = daysSince(d, now); return n >= back && n < back + 7 }
  const last = new Map<string, ScanRow>() // aynı ağaç hafta içinde iki kez tarandıysa son sayı geçerli
  for (const s of [...scans].sort((a, b) => a.created.localeCompare(b.created) || a.id - b.id)) if (inside(s.created)) last.set(`${s.row}-${s.col}`, s)
  const v = [...last.values()], halys = v.reduce((a, s) => a + s.halys, 0), ev = events.filter(e => inside(e.date)), tr = ev.filter(e => e.kind === 'tuzak')
  return { trees: v.length, halys, eggs: v.filter(s => s.eggs > 0).length, mean: v.length ? halys / v.length : null,
    trap: tr.length ? tr.reduce((a, e) => a + (e.count ?? 0), 0) : null, acts: ev.filter(e => e.kind !== 'tuzak'), top: v.filter(s => s.halys > 0).sort((a, b) => b.halys - a.halys).slice(0, 5) }
}
export function weekly(o: OrchardRow, scans: ScanRow[], events: EventRow[], now = new Date()): Weekly {
  const from = new Date(now); from.setDate(from.getDate() - 6)
  return { now: week(scans, events, now, 0), before: week(scans, events, now, 7), next: treesToCheck(o, scans, now), from, to: now }
}
export const change = (a: number | null, b: number | null) => a === null || b === null ? t('karşılaştırma yok', 'no comparison')
  : a === b ? t('önceki haftayla aynı', 'same as last week') : t(`önceki hafta ${fmt(b)}`, `last week ${fmt(b)}`)
export const fmt = (n: number | null) => n === null ? '—' : Number.isInteger(n) ? String(n) : t(n.toFixed(1).replace('.', ','), n.toFixed(1))
/** Bildirimde ve paylaşımda kullanılan kısa metin */
export function weeklyText(name: string, w: Weekly): string {
  const a = w.now
  if (!a.trees && a.trap === null) return t(`${name}: bu hafta kayıt yok. Birkaç ağacı tarayıp tuzak sayısını yazın.`, `${name}: no records this week. Scan a few trees and note the trap count.`)
  return [`${name}:`, a.trees ? t(`${a.trees} ağaç tarandı, ağaç başına ${fmt(a.mean)} kokarca (${change(a.mean, w.before.mean)}).`, `${a.trees} trees scanned, ${fmt(a.mean)} stink bugs per tree (${change(a.mean, w.before.mean)}).`) : '',
    a.trap !== null ? t(`Tuzaklarda ${a.trap} yeni kokarca (${change(a.trap, w.before.trap)}).`, `${a.trap} new in traps (${change(a.trap, w.before.trap)}).`) : '',
    a.top[0] ? t(`En yoğun: ${treeName(a.top[0].row, a.top[0].col)}, ${a.top[0].halys} kokarca.`, `Worst tree: ${treeName(a.top[0].row, a.top[0].col)}, ${a.top[0].halys}.`) : ''].filter(Boolean).join(' ')
}
