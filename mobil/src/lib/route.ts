/** Akıllı rota: önerilen ağaçları en az yürüyerek dolaşma sırası. En çok 8 ağaç için bütün sıralar denenir, sonuç kesin en kısadır. */
export type Stop = { r: number; c: number }
const dist = (a: Stop, b: Stop) => Math.hypot(a.r - b.r, a.c - b.c)
export const length = (s: Stop[]) => s.slice(1).reduce((t, x, i) => t + dist(s[i], x), 0)
/** Uzaklık "ağaç arası" birimindedir. Başlangıç serbesttir; eşitlikte önceliği yüksek (listede önce gelen) ağaçtan başlanır. */
export function walk<T extends Stop>(stops: T[]): { order: T[]; length: number } {
  if (stops.length > 8) stops = stops.slice(0, 8)
  let best = stops, top = length(stops)
  const go = (done: T[], left: T[], d: number) => {
    if (d >= top - 1e-9) return
    if (!left.length) { best = done; top = d; return }
    for (const x of left) go([...done, x], left.filter(y => y !== x), done.length ? d + dist(done[done.length - 1], x) : 0)
  }
  go([], stops, 0)
  return { order: best, length: top }
}
