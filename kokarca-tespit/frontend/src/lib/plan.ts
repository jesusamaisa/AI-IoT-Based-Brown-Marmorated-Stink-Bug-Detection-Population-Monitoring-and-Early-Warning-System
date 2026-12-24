/** "Bugün hangi ağaca bakayım?" ve mücadele öncesi/sonrası hesabı. Yalnızca kayıtlı taramalara dayanır. */
import type { EventRow, OrchardRow, ScanRow } from '../api'
import { t } from './i18n'

export const DAY = 86400000
/** YYYY-MM-DD ya da tam tarih -> yerel gün başlangıcı */
export const dayOf = (s: string | Date) => {
  const d = typeof s === 'string' ? new Date(s.length === 10 ? `${s}T00:00:00` : s) : s
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
}
export const daysSince = (s: string, now = new Date()) => Math.round((dayOf(now) - dayOf(s)) / DAY)
export const ago = (n: number) => n <= 0 ? t('bugün', 'today') : n === 1 ? t('dün', 'yesterday') : t(`${n} gün önce`, `${n} days ago`)
export const isoDay = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
export const treeName = (r: number, c: number) => t(`Sıra ${r + 1}, ağaç ${c + 1}`, `Row ${r + 1}, tree ${c + 1}`)

export type Pick = { r: number; c: number; reason: string; score: number }
export const OLD_DAYS = 14

export function byTree(scans: ScanRow[]) {
  const m = new Map<string, ScanRow[]>()
  for (const s of [...scans].sort((a, b) => a.created.localeCompare(b.created) || a.id - b.id)) {
    const k = `${s.row}-${s.col}`; m.set(k, [...(m.get(k) ?? []), s])
  }
  return m
}

/** Öncelik: yumurta > sayısı çok ya da artan > kalabalığın taranmamış komşusu > uzun süredir bakılmayan. Bugün taranan ağaç önerilmez. */
export function treesToCheck(o: Pick2D, scans: ScanRow[], now = new Date(), max = 5): Pick[] {
  const m = byTree(scans), out = new Map<string, Pick>()
  const put = (p: Pick) => { const k = `${p.r}-${p.c}`, q = out.get(k); if (!q || q.score < p.score) out.set(k, p) }
  if (!m.size) {
    const mr = Math.floor((o.rows - 1) / 2), mc = Math.floor((o.cols - 1) / 2)
    for (const [r, c] of [[0, 0], [0, o.cols - 1], [o.rows - 1, 0], [o.rows - 1, o.cols - 1], [0, mc], [mr, 0]])
      put({ r, c, score: 1, reason: t('Başlangıç için kenar ağacı: kokarca bahçeye çoğunlukla kenardan girer', 'Edge tree to start with: stink bugs mostly enter from the edge') })
    return [...out.values()].slice(0, max)
  }
  for (const v of m.values()) {
    const b = v[v.length - 1], a = v[v.length - 2], n = daysSince(b.created, now), when = ago(n)
    if (n <= 0) continue
    const at = { r: b.row, c: b.col }
    if (b.eggs > 0) put({ ...at, score: 1000 + b.eggs, reason: t(`Yumurta ya da yavru kümesi görülmüştü (${when})`, `Eggs or nymphs were seen (${when})`) })
    if (a && b.halys > a.halys) put({ ...at, score: 300 + 10 * b.halys + 10 * (b.halys - a.halys), reason: t(`Kokarca sayısı arttı: ${a.halys} → ${b.halys} (${when})`, `Count went up: ${a.halys} → ${b.halys} (${when})`) })
    if (b.halys >= 3) put({ ...at, score: 300 + 10 * b.halys, reason: t(`Son taramada ${b.halys} kokarca vardı (${when})`, `${b.halys} stink bugs in the last scan (${when})`) })
    if (n >= OLD_DAYS) put({ ...at, score: Math.min(99, n / 2), reason: t(`${n} gündür bakılmadı`, `Not checked for ${n} days`) })
    if (b.halys >= 6) for (const [dr, dc] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) {
      const r = b.row + dr, c = b.col + dc
      if (r >= 0 && c >= 0 && r < o.rows && c < o.cols && !m.has(`${r}-${c}`))
        put({ r, c, score: 100 + b.halys, reason: t(`Hiç taranmadı, yanındaki ağaçta ${b.halys} kokarca vardı`, `Never scanned; the tree next to it had ${b.halys}`) })
    }
  }
  return [...out.values()].sort((x, y) => y.score - x.score || x.r - y.r || x.c - y.c).slice(0, max)
}
type Pick2D = { rows: OrchardRow['rows']; cols: OrchardRow['cols'] }

/** Mücadele öncesi ve sonrası 21 gün içinde taranmış aynı ağaçların ortalaması. Neden-sonuç kanıtı değildir. */
export const EFFECT_DAYS = 21
export function effect(e: EventRow, scans: ScanRow[]) {
  const d = dayOf(e.date), b: number[] = [], a: number[] = []
  for (const v of byTree(scans).values()) {
    if (e.row !== null && (v[0].row !== e.row || v[0].col !== e.col)) continue
    const before = v.filter(s => dayOf(s.created) <= d && d - dayOf(s.created) <= EFFECT_DAYS * DAY).at(-1)
    const after = v.filter(s => dayOf(s.created) > d && dayOf(s.created) - d <= EFFECT_DAYS * DAY).at(-1)
    if (before && after) { b.push(before.halys); a.push(after.halys) }
  }
  const mean = (x: number[]) => x.reduce((t, y) => t + y, 0) / x.length
  return b.length ? { n: b.length, before: mean(b), after: mean(a) } : null
}

/** Son 7 günde yazılan tuzak kontrollerindeki yeni kokarca toplamı; kontrol yoksa null (0 sayılmaz). */
export function trapWeek(events: EventRow[], now = new Date()): number | null {
  const w = events.filter(e => e.kind === 'tuzak' && daysSince(e.date, now) >= 0 && daysSince(e.date, now) < 7)
  return w.length ? w.reduce((t, e) => t + (e.count ?? 0), 0) : null
}

export type Season = { years: number[]; emerge: number; places: { id: string; name: string; lat: number; lon: number; gen: number[]; t7: number[] }[] }
const T_LOW = 14.17 // gelişme eşiği (Nielsen ve ark. 2008)
/** Yılın bugünü için üç yıllık ortalamaya göre böceğin evresi. */
export function stage(s: Season, place: string, now = new Date()) {
  const p = s.places.find(x => x.id === place) ?? s.places[0]
  const doy = Math.min(365, Math.round((dayOf(now) - new Date(now.getFullYear(), 0, 1).getTime()) / DAY) + 1)
  const gen = p.gen[doy - 1], t7 = p.t7[doy - 1], winter = gen < s.emerge || (doy > 200 && t7 < T_LOW)
  const text = winter ? t('Kış dönemi', 'Winter') : gen < 1 ? t('Kışlaktan çıkanlar ve yavrular', 'Overwintered adults and nymphs') : gen < 2 ? t('1. kuşak erginleri', '1st generation adults') : t('2. kuşak erginleri', '2nd generation adults')
  const tip = winter ? t('Böcek bu dönemde çoğunlukla ağaçta değil; depo, çatı arası, odunluk ve duvar çatlağı gibi kuru yerlerde kışlar. Bu yerleri kontrol edin, gördüklerinizi toplayın.', 'The insect is mostly not on trees now; it overwinters in dry places such as sheds, attics, wood piles and wall cracks. Check these places and collect the ones you find.')
    : gen < 1 ? t('Yaprak altlarında yumurta kümesi ve yavru arayın. Bahçe kenarındaki ağaçlardan başlayın.', 'Look for egg masses and nymphs under leaves. Start with the trees at the edge.')
      : gen < 2 ? t('Bu yılın erginleri uçuyor. Tuzakları haftada bir sayın, kenar ağaçlarını ve çotanakları tarayın.', 'Adults of this year are flying. Count traps weekly; scan edge trees and nut clusters.')
        : t('Sayı bu dönemde en yüksek olabilir ve böcekler kışlak aramaya başlar. Hasat sonrası da tarayın, bina çevresini kontrol edin.', 'Numbers can peak now and the insects start looking for winter shelter. Keep scanning after harvest and check around buildings.')
  return { place: p, gen, t7, winter, text, tip }
}
