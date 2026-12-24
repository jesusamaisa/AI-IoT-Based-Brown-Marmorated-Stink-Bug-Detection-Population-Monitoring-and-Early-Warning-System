/** Çevrimdışı mod: uygulamaya gömülü anlık görüntüden (public/offline, tools/snapshot.py) veri. */
import { local } from '../platform'

const cache = new Map<string, Promise<unknown>>()
export function json<T>(name: string): Promise<T> {
  if (!cache.has(name)) {
    cache.set(name, fetch(local(`offline/${name}`)).then(r => {
      if (!r.ok) throw new Error(`çevrimdışı veri yok: ${name}`)
      return r.json()
    }).catch(e => { cache.delete(name); throw e }))
  }
  return cache.get(name) as Promise<T>
}

/** Bulanık risk: snapshot.py'nin ızgarasında üç doğrusal ara değerleme. */
type Grid = { axes: { new7: number[]; gen: number[]; t: number[] }; values: number[] }
export async function fuzzyOffline(new7: number, gen: number, t: number) {
  const g = await json<Grid>('fuzzy_grid.json')
  const ax = [g.axes.new7, g.axes.gen, g.axes.t]
  const pos = [new7, gen, t].map((v, d) => {
    const a = ax[d], x = Math.min(a[a.length - 1], Math.max(a[0], v))
    let i = Math.min(a.length - 2, Math.max(0, Math.floor((x - a[0]) / (a[1] - a[0]))))
    while (i < a.length - 2 && x > a[i + 1]) i++
    return { i, f: (x - a[i]) / (a[i + 1] - a[i]) }
  })
  const [nJ, nK] = [ax[1].length, ax[2].length]
  const at = (i: number, j: number, k: number) => g.values[(i * nJ + j) * nK + k]
  let r = 0
  for (const di of [0, 1]) for (const dj of [0, 1]) for (const dk of [0, 1]) {
    const w = (di ? pos[0].f : 1 - pos[0].f) * (dj ? pos[1].f : 1 - pos[1].f) * (dk ? pos[2].f : 1 - pos[2].f)
    r += w * at(pos[0].i + di, pos[1].i + dj, pos[2].i + dk)
  }
  r = Math.round(r * 10) / 10
  return { risk: r, label: r >= 60 ? 'yüksek' : r >= 35 ? 'orta' : 'düşük' }
}

/** Telefonda yapılan bildirimler: sunucu yokken cihazda saklanır. */
export type Report = { id: number; created: string; lat: number; lon: number; species: string; count: number; note: string }
const RK = 'kokarca.localReports'
export const localReports = (): Report[] => JSON.parse(localStorage.getItem(RK) ?? '[]')
export function addLocalReport(r: Omit<Report, 'id' | 'created'>) {
  const all = localReports()
  const d = new Date(), p = (n: number) => String(n).padStart(2, '0')
  const created = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
  all.unshift({ ...r, id: -(all.length + 1), created })
  localStorage.setItem(RK, JSON.stringify(all))
}
