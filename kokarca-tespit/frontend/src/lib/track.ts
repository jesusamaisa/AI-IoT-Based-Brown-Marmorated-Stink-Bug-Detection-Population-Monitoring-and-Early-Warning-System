/** Aynı böceği bir kez sayma: kamera hareketi kestirimi, izler ve sonuç. Video taraması ile canlı kamera ortak kullanır.
 *  Ana projedeki kokarca.tree_scan ile aynı mantık; ORB yerine blok eşleme ile kayma + dönme + ölçek kestirilir. */
import type { TreeScanResponse, TreeTrack } from '../api'

export type Box = { x1: number; y1: number; x2: number; y2: number; c: number; s: number }
export const TR: Record<string, string> = {
  halyomorpha_halys: 'Kahverengi kokarca', palomena_prasina: 'Yeşil kokarca',
  nezara_viridula: 'Güney yeşil kokarcası', diger_bocek: 'Diğer böcek',
  yumurta_kumesi: 'Yumurta / yavru kümesi',
}
export const CLS = ['halyomorpha_halys', 'palomena_prasina', 'nezara_viridula', 'diger_bocek', 'yumurta_kumesi']
export const KOK = new Set(CLS.slice(0, 3))
export const COLORS: Record<string, string> = {
  halyomorpha_halys: '#ff8c00', palomena_prasina: '#3cc83c', nezara_viridula: '#00c8c8', diger_bocek: '#c83cc8', yumurta_kumesi: '#e63c3c',
}

// ------------------------------------------------------------------ kamera kayması
export type Gray = { w: number; h: number; d: Float32Array }
/** Yerel ortalaması çıkarılmış gri görüntü: parlaklık değişimi kayma kestirimini bozmasın. */
export function toGray(rgba: Uint8ClampedArray, w: number, h: number): Gray {
  const g = new Float32Array(w * h)
  for (let i = 0; i < g.length; i++) g[i] = 0.299 * rgba[i * 4] + 0.587 * rgba[i * 4 + 1] + 0.114 * rgba[i * 4 + 2]
  const I = new Float64Array((w + 1) * (h + 1)), R = 4, d = new Float32Array(w * h)
  for (let y = 0; y < h; y++) for (let x = 0, s = 0; x < w; x++) { s += g[y * w + x]; I[(y + 1) * (w + 1) + x + 1] = I[y * (w + 1) + x + 1] + s }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const x0 = Math.max(0, x - R), y0 = Math.max(0, y - R), x1 = Math.min(w, x + R + 1), y1 = Math.min(h, y + R + 1)
    d[y * w + x] = g[y * w + x] - (I[y1 * (w + 1) + x1] - I[y0 * (w + 1) + x1] - I[y1 * (w + 1) + x0] + I[y0 * (w + 1) + x0]) / ((x1 - x0) * (y1 - y0))
  }
  return { w, h, d }
}
function half(a: Gray): Gray {
  const w = a.w >> 1, h = a.h >> 1, d = new Float32Array(w * h)
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = 2 * y * a.w + 2 * x; d[y * w + x] = (a.d[i] + a.d[i + 1] + a.d[i + a.w] + a.d[i + a.w + 1]) / 4 }
  return { w, h, d }
}
/** b(x+dx, y+dy) ≈ a(x, y) için normalize çapraz ilinti */
function ncc(a: Gray, b: Gray, dx: number, dy: number, step: number): number {
  let ab = 0, aa = 0, bb = 0
  for (let y = Math.max(0, -dy); y < Math.min(a.h, a.h - dy); y += step) {
    let i = y * a.w + Math.max(0, -dx), k = (y + dy) * a.w + Math.max(0, -dx) + dx
    for (let x = Math.max(0, -dx); x < Math.min(a.w, a.w - dx); x += step, i += step, k += step) { const p = a.d[i], q = b.d[k]; ab += p * q; aa += p * p; bb += q * q }
  }
  return ab / Math.sqrt(aa * bb + 1e-9)
}
/** Önceki kareden yeni kareye kayma (küçük görüntü pikseli) ve güven. */
export function shift(a: Gray, b: Gray, reach = 0.55): { dx: number; dy: number; ok: boolean } {
  const A = half(a), B = half(b), mx = Math.round(A.w * reach), my = Math.round(A.h * reach)
  let best = { s: -1, dx: 0, dy: 0 }
  for (let dy = -my; dy <= my; dy++) for (let dx = -mx; dx <= mx; dx++) { const s = ncc(A, B, dx, dy, 2); if (s > best.s) best = { s, dx, dy } }
  let f = { s: -1, dx: 0, dy: 0 }
  for (let dy = best.dy * 2 - 2; dy <= best.dy * 2 + 2; dy++) for (let dx = best.dx * 2 - 2; dx <= best.dx * 2 + 2; dx++) { const s = ncc(a, b, dx, dy, 1); if (s > f.s) f = { s, dx, dy } }
  return { dx: f.dx, dy: f.dy, ok: f.s > 0.25 }
}

/** Benzerlik dönüşümü: x' = a·x − b·y + tx, y' = b·x + a·y + ty */
export type Move = { a: number; b: number; tx: number; ty: number; ok: boolean }
export const STILL: Move = { a: 1, b: 0, tx: 0, ty: 0, ok: true }
type Pair = { x: number; y: number; u: number; v: number }
function fit(p: Pair[]): Move {
  let mx = 0, my = 0, mu = 0, mv = 0
  for (const q of p) { mx += q.x; my += q.y; mu += q.u; mv += q.v }
  mx /= p.length; my /= p.length; mu /= p.length; mv /= p.length
  let A = 0, B = 0, D = 0
  for (const q of p) { const x = q.x - mx, y = q.y - my, u = q.u - mu, v = q.v - mv; A += x * u + y * v; B += x * v - y * u; D += x * x + y * y }
  const a = A / (D || 1), b = B / (D || 1)
  return { a, b, tx: mu - a * mx + b * my, ty: mv - b * mx - a * my, ok: true }
}
/** Bir bloğun yeni karedeki yeri (alt piksel). (gx, gy): genel kayma */
function matchBlock(a: Gray, b: Gray, x0: number, y0: number, n: number, gx: number, gy: number, R: number): Pair | null {
  const W = 2 * R + 1, sc = new Float32Array(W * W).fill(-1)
  let best = -1, bi = 0
  for (let j = -R; j <= R; j++) for (let i = -R; i <= R; i++) {
    const X = x0 + gx + i, Y = y0 + gy + j
    if (X < 0 || Y < 0 || X + n > b.w || Y + n > b.h) continue
    let ab = 0, aa = 0, bb = 0
    for (let y = 0; y < n; y++) for (let x = 0, k = (y0 + y) * a.w + x0, m = (Y + y) * b.w + X; x < n; x++, k++, m++) { const p = a.d[k], q = b.d[m]; ab += p * q; aa += p * p; bb += q * q }
    const s = ab / Math.sqrt(aa * bb + 1e-9), t = (j + R) * W + i + R
    sc[t] = s
    if (s > best) { best = s; bi = t }
  }
  const i = bi % W, j = (bi / W) | 0
  if (best < 0.5 || i === 0 || j === 0 || i === W - 1 || j === W - 1) return null
  const sub = (l: number, c: number, r: number) => { const d = l - 2 * c + r; return l < 0 || r < 0 || d >= 0 ? 0 : 0.5 * (l - r) / d }
  const c = (n - 1) / 2
  return { x: x0 + c, y: y0 + c, u: x0 + c + gx + i - R + sub(sc[bi - 1], best, sc[bi + 1]), v: y0 + c + gy + j - R + sub(sc[bi - W], best, sc[bi + W]) }
}
/** Önceki kareden yeni kareye kamera hareketi (küçük görüntü pikselinde). */
export function motion(a: Gray, b: Gray, reach?: number): Move {
  const g = shift(a, b, reach)
  if (!g.ok) return { ...STILL, ok: false }
  const n = 20, step = 14, R = 7, p: Pair[] = []
  for (let y = 2; y + n < a.h - 1; y += step) for (let x = 2; x + n < a.w - 1; x += step) { const q = matchBlock(a, b, x, y, n, g.dx, g.dy, R); if (q) p.push(q) }
  const plain: Move = { a: 1, b: 0, tx: g.dx, ty: g.dy, ok: true }
  if (p.length < 6) return plain
  // RANSAC: rastgele iki bloktan dönüşüm, en çok bloğun uyduğu kazanır
  const err = (m: Move, q: Pair) => Math.hypot(m.a * q.x - m.b * q.y + m.tx - q.u, m.b * q.x + m.a * q.y + m.ty - q.v)
  let top: Pair[] = [], seed = 1
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  for (let k = 0; k < 120; k++) {
    const i = p[(rnd() * p.length) | 0], j = p[(rnd() * p.length) | 0]
    if (Math.hypot(i.x - j.x, i.y - j.y) < 25) continue
    const m = fit([i, j]), inl = p.filter(q => err(m, q) < 0.8)
    if (inl.length > top.length) top = inl
  }
  if (top.length < Math.max(5, 0.3 * p.length)) return plain
  let m = fit(top)
  const again = p.filter(q => err(m, q) < 0.8)
  if (again.length >= 5) m = fit(again)
  const z = Math.hypot(m.a, m.b)
  return z > 0.6 && z < 1.6 ? m : plain
}

/** Aynı böceğe iki tür için çizilen kutulardan güveni yükseği kalır. */
export function dedupe(boxes: Box[]): Box[] {
  const keep: Box[] = [], egg = CLS.indexOf('yumurta_kumesi')
  for (const d of [...boxes].sort((a, b) => b.s - a.s)) {
    const dup = keep.some(k => {
      const inter = Math.max(0, Math.min(d.x2, k.x2) - Math.max(d.x1, k.x1)) * Math.max(0, Math.min(d.y2, k.y2) - Math.max(d.y1, k.y1))
      const a = (d.x2 - d.x1) * (d.y2 - d.y1), b = (k.x2 - k.x1) * (k.y2 - k.y1)
      return inter / Math.max(1, a + b - inter) > 0.5 || (inter / Math.max(1, Math.min(a, b)) > 0.85 && d.c !== egg && k.c !== egg)
    })
    if (!dup) keep.push(d)
  }
  return keep
}

// ------------------------------------------------------------------ izler
export type Track = { id: number; x: number; y: number; w: number; h: number; hits: number; inner: number; lost: number; drift: number; first: number; last: number
  votes: Record<string, number>; best: number; crop: string | null; size: number }
/** Tür adı bu güvenin altındaysa (doğrulamada seçildi: outputs/live_eval.json) ya da oylar bölünmüşse söylenmez, "türü belirsiz" denir. */
export const SURE = 0.75
export const unsureConf = (conf: number, cls: string) => cls !== 'yumurta_kumesi' && conf < SURE
export function unsure(k: Track): boolean {
  const v = Object.values(k.votes), c = Counter.cls(k)
  return unsureConf(k.best, c) || Math.max(...v) < 0.65 * v.reduce((a, b) => a + b, 0)
}
export class Counter {
  tracks: Track[] = []; private n = 0
  readonly minHits: number
  constructor(minHits = 3) { this.minHits = minHits }
  static cls(t: Track) { return Object.entries(t.votes).sort((a, b) => b[1] - a[1])[0][0] }

  /** Kamera hareketini izlere uygula. weight: hareket kestirilemeyen adımda belirsizlik ne kadar artsın */
  move(m: Move, weight = 0.6) {
    const z = Math.hypot(m.a, m.b)
    for (const k of this.tracks) {
      if (m.ok) { [k.x, k.y] = [m.a * k.x - m.b * k.y + m.tx, m.b * k.x + m.a * k.y + m.ty]; k.w *= z; k.h *= z } else k.drift += weight
    }
  }
  update(all: Box[], m: Move, t: number, crop?: (b: Box) => string | null, W = Infinity, H = Infinity): [Track, Box][] {
    const boxes = dedupe(all)
    this.move(m)
    for (const k of this.tracks) k.lost++
    const cand: { c: number; k: Track; b: Box }[] = []
    for (const k of this.tracks) for (const b of boxes) {
      const w = b.x2 - b.x1, h = b.y2 - b.y1, size = Math.max((k.w + k.h) / 2, (w + h) / 2, 1)
      const dist = Math.hypot((b.x1 + b.x2) / 2 - k.x, (b.y1 + b.y2) / 2 - k.y) / size, ratio = Math.sqrt((w * h) / Math.max(1, k.w * k.h))
      if (dist < 1.1 + Math.min(1.5, k.drift + 0.02 * k.lost) && ratio > 0.4 && ratio < 2.5) cand.push({ c: dist + 0.2 * Math.abs(Math.log(ratio)) + 0.005 * k.lost, k, b })
    }
    cand.sort((a, b) => a.c - b.c)
    const pairs: [Track, Box][] = [], usedK = new Set<Track>(), usedB = new Set<Box>()
    for (const { k, b } of cand) if (!usedK.has(k) && !usedB.has(b)) { usedK.add(k); usedB.add(b); pairs.push([k, b]) }
    for (const b of boxes) if (!usedB.has(b)) {
      const k: Track = { id: ++this.n, x: 0, y: 0, w: 0, h: 0, hits: 0, inner: 0, lost: 0, drift: 0, first: t, last: t, votes: {}, best: 0, crop: null, size: 0 }
      this.tracks.push(k); pairs.push([k, b])
    }
    for (const [k, b] of pairs) {
      const a = k.hits ? 0.7 : 1
      k.x += a * ((b.x1 + b.x2) / 2 - k.x); k.y += a * ((b.y1 + b.y2) / 2 - k.y)
      k.w += a * (b.x2 - b.x1 - k.w); k.h += a * (b.y2 - b.y1 - k.h)
      const ex = Number.isFinite(W) ? 0.006 * W : -Infinity, ey = Number.isFinite(H) ? 0.006 * H : -Infinity
      if (b.x1 > ex && b.y1 > ey && b.x2 < W - ex && b.y2 < H - ey) k.inner++
      k.hits++; k.lost = 0; k.drift = 0; k.last = t
      const c = CLS[b.c]; k.votes[c] = (k.votes[c] ?? 0) + b.s
      if (b.s > k.best) { k.best = b.s; if (Number.isFinite(W)) k.size = Math.sqrt((b.x2 - b.x1) * (b.y2 - b.y1)) / Math.max(W, H); if (crop) k.crop = crop(b) }
    }
    this.tracks = this.tracks.filter(k => k.lost <= (k.hits >= this.minHits ? 600 : 6))
    return pairs
  }
  confirmed(k: Track) { return k.hits >= this.minHits && (this.minHits === 1 || k.inner >= 1) }
  /** Yalnızca kenardan yarım görünen iz sayılmaz (tek fotoğrafta, minHits=1 iken sayılır). */
  result() { return this.tracks.filter(k => this.confirmed(k)) }
}

// ------------------------------------------------------------------ kare ve sonuç
export type Frame = HTMLCanvasElement
export function cropper(c: Frame) {
  return (b: Box) => {
    const p = 0.35 * Math.max(b.x2 - b.x1, b.y2 - b.y1), x = Math.max(0, b.x1 - p), y = Math.max(0, b.y1 - p)
    const w = Math.min(c.width, b.x2 + p) - x, h = Math.min(c.height, b.y2 + p) - y, k = 220 / Math.max(w, h)
    const o = document.createElement('canvas'); o.width = Math.round(w * k); o.height = Math.round(h * k)
    o.getContext('2d')!.drawImage(c, x, y, w, h, 0, 0, o.width, o.height)
    return o.toDataURL('image/jpeg', 0.8)
  }
}
export function annotate(c: Frame, pairs: [Track, Box][], minHits: number): string {
  const g = c.getContext('2d')!, th = Math.max(2, Math.round(c.width / 300))
  g.lineWidth = th; g.font = `bold ${th * 7}px sans-serif`
  for (const [k, b] of pairs) {
    g.strokeStyle = g.fillStyle = k.hits >= minHits ? COLORS[Counter.cls(k)] : '#aaa'
    g.strokeRect(b.x1, b.y1, b.x2 - b.x1, b.y2 - b.y1); g.fillText(`#${k.id}`, b.x1, Math.max(th * 7, b.y1 - 4))
  }
  return c.toDataURL('image/jpeg', 0.82)
}
export function finish(kind: 'video' | 'photos', ks: Track[], best: string | null, frames: number, seconds: number, tl: { t: number; visible: number }[]): TreeScanResponse {
  const tracks: TreeTrack[] = ks.map(k => { const c = Counter.cls(k); return { id: k.id, cls: c, label_tr: TR[c], conf: k.best, hits: k.hits, first: k.first, last: k.last, crop: k.crop, size: k.size, unsure: unsure(k) } })
    .sort((a, b) => Number(!KOK.has(a.cls)) - Number(!KOK.has(b.cls)) || b.conf - a.conf)
  const counts = Object.fromEntries(CLS.map(c => [c, tracks.filter(t => t.cls === c).length]))
  return { kind, summary: { counts, counts_tr: Object.fromEntries(CLS.map(c => [TR[c], counts[c]])), kokarca_total: tracks.filter(t => KOK.has(t.cls)).length },
    tracks, best_frame: best, frames, seconds, naive_sum: tl.reduce((a, p) => a + p.visible, 0), timeline: tl }
}
export const draw = (src: CanvasImageSource, w: number, h: number, max: number): Frame => {
  const s = Math.min(1, max / Math.max(w, h)), c = document.createElement('canvas')
  c.width = Math.round(w * s); c.height = Math.round(h * s)
  c.getContext('2d', { willReadFrequently: true })!.drawImage(src, 0, 0, c.width, c.height)
  return c
}
