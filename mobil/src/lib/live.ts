/** Canlı kamera: her karede takip, arka planda model. Model yavaşsa bile kutular kamera hareketiyle birlikte kayar. */
import type { TreeScanResponse } from '../api'
import { measure, LIMITS } from './quality'
import { annotate, Counter, cropper, draw, finish, KOK, motion, STILL, toGray, unsure, type Box, type Gray, type Move, type Track } from './track'

/** Eşikler doğrulama fotoğraflarında seçildi (ana proje: outputs/live_eval.json). */
export const LIVE = { hassas: { size: 640, conf: 0.35, gap: 100 }, normal: { size: 416, conf: 0.3, gap: 100 }, tasarruf: { size: 320, conf: 0.25, gap: 500 } } as const
/** Cihaz yetişemezse sırayla küçülen modeller. Uzaktaki böcekte büyük giriş belirgin biçimde daha iyi: önce o denenir. */
const NEXT = { hassas: { to: 'normal', over: 450 }, normal: { to: 'tasarruf', over: 700 }, tasarruf: null } as const
export type LiveMode = keyof typeof LIVE
export type Shot = { id: number; url: string; count: number; at: number }
export type LiveState = { total: number; halys: number; visible: number; ms: number; fps: number; seconds: number; hint: '' | 'uzak' | 'karanlık' | 'bulanık' | 'hızlı' }
type Detect = (img: HTMLCanvasElement, size: number, conf: number) => Promise<Box[]>
type Hooks = { state(s: LiveState): void; found(total: number, t: Track): void; shot(s: Shot): void; slow(m: LiveMode): void; error(m: string): void }

/** Son canlı taramanın sonucu; "Ağaç tara" sayfası buradan alıp kaydettirir. */
export const lastLive: { result: TreeScanResponse | null } = { result: null }

const join = (n: Move, o: Move): Move => ({ a: n.a * o.a - n.b * o.b, b: n.b * o.a + n.a * o.b,
  tx: n.a * o.tx - n.b * o.ty + n.tx, ty: n.b * o.tx + n.a * o.ty + n.ty, ok: n.ok && o.ok })
const apply = (m: Move, b: Box): Box => {
  const z = Math.hypot(m.a, m.b), x = (b.x1 + b.x2) / 2, y = (b.y1 + b.y2) / 2, w = (b.x2 - b.x1) * z / 2, h = (b.y2 - b.y1) * z / 2
  const X = m.a * x - m.b * y + m.tx, Y = m.b * x + m.a * y + m.ty
  return { ...b, x1: X - w, y1: Y - h, x2: X + w, y2: Y + h }
}
const COLORS: Record<string, string> = { halyomorpha_halys: '#ff8c00', palomena_prasina: '#3cc83c', nezara_viridula: '#00c8c8', diger_bocek: '#d06ad0', yumurta_kumesi: '#ff5a5a' }

export class LiveScan {
  readonly ctr = new Counter()
  mode: LiveMode; focus: number | null = null; paused = false
  private stopped = false; private raf = 0; private prev: Gray | null = null; private since: Move = STILL
  private busy = false; private lastDet = 0; private lastTick = 0; private t0 = performance.now()
  private known = new Set<number>(); private shots = 0; private shotAt = -1e9; private shotCount = 0
  private times: number[] = []; private tl: { t: number; visible: number }[] = []; private best: string | null = null; private top = -1
  private ms = 0; private fps = 0; private hint: LiveState['hint'] = ''; private speed = 0; private W = 0; private H = 0; private errors = 0
  private video: HTMLVideoElement; private over: HTMLCanvasElement; private inset: HTMLCanvasElement; private detect: Detect; private hooks: Hooks

  constructor(video: HTMLVideoElement, over: HTMLCanvasElement, inset: HTMLCanvasElement, mode: LiveMode, detect: Detect, hooks: Hooks) {
    this.video = video; this.over = over; this.inset = inset; this.mode = mode; this.detect = detect; this.hooks = hooks
    this.raf = requestAnimationFrame(this.tick)
  }
  stop() { this.stopped = true; cancelAnimationFrame(this.raf) }
  result(): TreeScanResponse { return finish('video', this.ctr.result(), this.best, this.tl.length, Math.round((performance.now() - this.t0) / 100) / 10, this.tl) }
  private kok() { return this.ctr.result().filter(k => KOK.has(Counter.cls(k))) }
  private visible() { return this.ctr.tracks.filter(k => k.lost <= 3 && k.x > 0 && k.y > 0 && k.x < this.W && k.y < this.H) }

  /** Ekrandaki noktaya (0–1) en yakın böceği yakınlaştır */
  pick(px: number, py: number) {
    const x = px * this.W, y = py * this.H
    const k = this.visible().map(q => ({ q, d: Math.hypot(q.x - x, q.y - y) / Math.max(q.w, q.h, this.W * 0.08) })).sort((a, b) => a.d - b.d)[0]
    this.focus = k && k.d < 1.2 ? k.q.id : null
  }

  private tick = (now: number) => {
    if (this.stopped) return
    this.raf = requestAnimationFrame(this.tick)
    const v = this.video, eco = this.mode === 'tasarruf'
    if (this.paused || v.readyState < 2 || !v.videoWidth || now - this.lastTick < (eco ? 110 : 60)) return
    this.fps = 0.8 * this.fps + 0.2 * (1000 / Math.max(1, now - this.lastTick)); this.lastTick = now
    const s = Math.min(1, 1280 / Math.max(v.videoWidth, v.videoHeight)), W = Math.round(v.videoWidth * s), H = Math.round(v.videoHeight * s)
    if (W !== this.W || H !== this.H) { // telefon döndü: eski izlerin yeri artık geçersiz
      if (this.W) for (const k of this.ctr.tracks) k.lost = Math.max(k.lost, 7), k.x = -1e6
      this.W = W; this.H = H; this.prev = null; this.over.width = W; this.over.height = H
    }
    // 1) kamera hareketi (küçük gri görüntü)
    const q = 128 / Math.max(W, H), gw = Math.max(48, Math.round(W * q)) & ~1, gh = Math.max(48, Math.round(H * q)) & ~1
    const g = this.gray(v, gw, gh), k = W / gw
    if (this.prev) {
      const m0 = motion(this.prev, g, 0.22), m = { ...m0, tx: m0.tx * k, ty: m0.ty * k }
      this.speed = 0.6 * this.speed + 0.4 * (m.ok ? Math.hypot(m.tx + (m.a - 1) * W / 2, m.ty + (m.a - 1) * H / 2) / W : 0.2)
      this.ctr.move(m, 0.15); this.since = join(m, this.since)
    }
    this.prev = g
    // 2) sıra geldiyse model
    if (!this.busy && now - this.lastDet >= LIVE[this.mode].gap) void this.run(draw(v, v.videoWidth, v.videoHeight, 1280))
    this.paint()
  }
  private gc = document.createElement('canvas')
  private gray(v: HTMLVideoElement, w: number, h: number): Gray {
    if (this.gc.width !== w || this.gc.height !== h) { this.gc.width = w; this.gc.height = h }
    const x = this.gc.getContext('2d', { willReadFrequently: true })!; x.drawImage(v, 0, 0, w, h)
    return toGray(x.getImageData(0, 0, w, h).data, w, h)
  }

  private async run(frame: HTMLCanvasElement) {
    this.busy = true; this.since = STILL
    const t = (performance.now() - this.t0) / 1000, c = LIVE[this.mode], a = performance.now(), W = this.W
    try {
      const raw = await this.detect(frame, c.size, c.conf)
      if (this.stopped || W !== this.W) return
      if (!this.tl.length) this.t0 = performance.now() // süre, model hazır olunca başlar
      this.errors = 0; this.ms = performance.now() - a; this.lastDet = performance.now()
      const orig = new Map<Box, Box>(), moved = raw.map(b => { const m = apply(this.since, b); orig.set(m, b); return m })
      if (!this.since.ok) for (const q of this.ctr.tracks) q.drift += 0.3
      const cut = cropper(frame), pairs = this.ctr.update(moved, STILL, t, b => cut(orig.get(b)!), frame.width, frame.height)
      const seen = pairs.filter(([q]) => this.ctr.confirmed(q) && KOK.has(Counter.cls(q)))
      this.tl.push({ t, visible: seen.length })
      const fresh = this.kok().filter(q => !this.known.has(q.id))
      for (const q of fresh) { this.known.add(q.id); this.focus = q.id }
      if (fresh.length) this.hooks.found(this.kok().length, fresh[fresh.length - 1])
      if (this.tl.length % 4 === 1 || (seen.length && t - this.shotAt > 1.5)) this.photo(frame, pairs.map(([q, b]) => [q, orig.get(b)!]), seen.length, t)
      // 3) yavaş telefon: küçük modele geç
      this.times = [...this.times, this.ms].slice(-5)
      const n = NEXT[this.mode]
      if (n && this.times.length === 5 && [...this.times].sort((x, y) => x - y)[2] > n.over) { this.mode = n.to; this.times = []; this.hooks.slow(n.to) }
      this.emit(seen.length, t)
    } catch (e) { this.lastDet = performance.now() + 1000; if (++this.errors === 3) this.hooks.error((e as Error).message) } finally { this.busy = false }
  }

  /** Görüntü yeterince netse kareyi kendiliğinden sakla; değilse ne yapılacağını söyle. */
  private photo(frame: HTMLCanvasElement, pairs: [Track, Box][], seen: number, t: number) {
    const z = measure(frame, frame.width, frame.height), sizes = pairs.map(([q]) => q.size).filter(x => x > 0).sort((a, b) => a - b)
    this.hint = z.bright < LIMITS.bright ? 'karanlık' : this.speed > 0.06 ? 'hızlı' : z.sharp < LIMITS.sharp ? 'bulanık'
      : sizes.length && sizes[sizes.length >> 1] < LIMITS.size ? 'uzak' : ''
    if (!seen) return
    const clear = z.bright >= LIMITS.bright && z.sharp >= LIMITS.sharp && this.speed < 0.03
    const total = this.known.size, wanted = clear && this.shots < 12 && (total > this.shotCount || t - this.shotAt > 15)
    if (!wanted && seen <= this.top) return
    const url = annotate(frame, pairs, this.ctr.minHits)
    if (seen > this.top) { this.top = seen; this.best = url }
    if (wanted) { this.shots++; this.shotAt = t; this.shotCount = total; this.hooks.shot({ id: this.shots, url, count: seen, at: t }) }
  }
  private emit(visible: number, seconds: number) {
    const k = this.kok()
    this.hooks.state({ total: k.length, halys: k.filter(q => Counter.cls(q) === 'halyomorpha_halys').length, visible, ms: Math.round(this.ms), fps: Math.round(this.fps), seconds, hint: this.hint })
  }

  private paint() {
    const g = this.over.getContext('2d')!, th = Math.max(2, Math.round(this.W / 260))
    g.clearRect(0, 0, this.W, this.H); g.lineWidth = th; g.font = `bold ${th * 7}px sans-serif`
    const vis = this.visible()
    for (const k of vis) {
      const ok = this.ctr.confirmed(k), c = Counter.cls(k)
      if (!ok && k.lost > 0) continue
      g.strokeStyle = ok ? COLORS[c] : 'rgba(255,255,255,.7)'; g.setLineDash(ok ? [] : [th * 3, th * 2])
      g.strokeRect(k.x - k.w / 2, k.y - k.h / 2, k.w, k.h)
      if (!ok) continue
      const txt = unsure(k) ? '?' : `#${k.id}`, y = Math.max(th * 8, k.y - k.h / 2)
      g.fillStyle = COLORS[c]; g.fillRect(k.x - k.w / 2 - th / 2, y - th * 8, g.measureText(txt).width + th * 3, th * 8)
      g.fillStyle = '#000'; g.fillText(txt, k.x - k.w / 2 + th, y - th * 2)
    }
    g.setLineDash([])
    // yakınlaştırılmış pencere
    const f = vis.find(k => k.id === this.focus) ?? vis.filter(k => this.ctr.confirmed(k)).sort((a, b) => b.w * b.h - a.w * a.h)[0]
    this.inset.style.visibility = f ? 'visible' : 'hidden'
    if (f) {
      const s = this.video.videoWidth / this.W, d = Math.min(this.W, this.H, Math.max(f.w, f.h) * 1.7) * s, x = this.inset.getContext('2d')!
      x.fillStyle = '#000'; x.fillRect(0, 0, this.inset.width, this.inset.height)
      x.drawImage(this.video, f.x * s - d / 2, f.y * s - d / 2, d, d, 0, 0, this.inset.width, this.inset.height)
    }
  }
}
