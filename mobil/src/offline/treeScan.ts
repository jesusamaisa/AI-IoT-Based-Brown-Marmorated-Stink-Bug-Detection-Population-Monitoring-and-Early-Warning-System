/** Cihazda ağaç tarama: videodan kare al, YOLO11n ağaç modeliyle böcek bul, kamera hareketini izleyip tekrar sayma.
 *  Ana projedeki kokarca.tree_scan ile aynı mantık; ORB yerine blok eşleme ile kayma + dönme + ölçek kestirilir. */
import type { TreeScanResponse } from '../api'
import { annotate, Counter, cropper, draw, finish, KOK, motion, STILL, toGray, type Gray, type Track } from '../lib/track'
import { runModel } from './detector'

const FPS = 3, MAX_SECONDS = 60
async function scanVideo(file: File, conf: number, onProgress?: (p: number) => void): Promise<TreeScanResponse> {
  const v = document.createElement('video'), url = URL.createObjectURL(file)
  v.muted = true; v.playsInline = true; v.preload = 'auto'; v.src = url
  const wait = (ev: string, ms: number) => new Promise<void>((res, rej) => {
    const t = setTimeout(() => rej(new Error('Video okunamadı')), ms)
    v.addEventListener(ev, () => { clearTimeout(t); res() }, { once: true })
    v.addEventListener('error', () => { clearTimeout(t); rej(new Error('Bu video biçimi telefonda açılamadı')) }, { once: true })
  })
  try {
    await wait('loadeddata', 20000)
    if (!Number.isFinite(v.duration)) { const w = wait('durationchange', 8000).catch(() => {}); v.currentTime = 1e6; await w; }
    const dur = Math.min(MAX_SECONDS, Number.isFinite(v.duration) ? v.duration : MAX_SECONDS), n = Math.max(1, Math.floor(dur * FPS))
    const ctr = new Counter(), tl: { t: number; visible: number }[] = []
    let prev: Gray | null = null, best: string | null = null, top = -1
    const seek = async (t: number) => { v.pause(); const w = wait('seeked', 8000); v.currentTime = Math.max(0.001, t); await w; return t }
    /** Videoyu oynatıp t anına gelen ilk karede durur. Kareden kareye atlamak her seferinde önceki ana kareden çözmeyi gerektirdiği için çok yavaştır. */
    const playTo = (t: number) => new Promise<number>((ok, no) => {
      const stop = setTimeout(() => { live = false; no(new Error('oynatma takıldı')) }, 4000)
      let live = true
      const on = (_: number, m: { mediaTime: number }) => {
        if (!live) return
        if (m.mediaTime < t - 0.02) { v.requestVideoFrameCallback(on); return }
        live = false; clearTimeout(stop); v.pause(); ok(m.mediaTime)
      }
      v.requestVideoFrameCallback(on); v.play().catch(e => { live = false; clearTimeout(stop); no(e) })
    })
    let canPlay = 'requestVideoFrameCallback' in v, last = -1
    v.playbackRate = 2
    for (let i = 0; i < n; i++) {
      const want = i / FPS
      let t = want
      if (i && canPlay && !v.ended) {
        try {
          t = await playTo(want)
          if (t - last > 2.2 / FPS) t = await seek(want) // cihaz yetişemedi, arada kare atladı: geri dön
        } catch { canPlay = false; t = await seek(want) }
      } else await seek(want)
      last = t
      const c = draw(v, v.videoWidth, v.videoHeight, 1280)
      const gw = 160, gh = Math.max(24, Math.round(160 * c.height / c.width)) & ~1, gc = document.createElement('canvas')
      gc.width = gw; gc.height = gh
      const gx = gc.getContext('2d', { willReadFrequently: true })!; gx.drawImage(c, 0, 0, gw, gh)
      const gray = toGray(gx.getImageData(0, 0, gw, gh).data, gw, gh), m = prev ? motion(prev, gray) : STILL
      prev = gray
      const boxes = await runModel('agac_yolo11n_640', 640, c, c.width, c.height, conf)
      const k = c.width / gw, pairs = ctr.update(boxes, { ...m, tx: m.tx * k, ty: m.ty * k }, t, cropper(c), c.width, c.height)
      const vis = pairs.filter(([q]) => q.hits >= ctr.minHits && KOK.has(Counter.cls(q))).length
      tl.push({ t, visible: vis })
      if (vis > top) { top = vis; best = annotate(c, pairs, ctr.minHits) }
      onProgress?.((i + 1) / n)
    }
    return finish('video', ctr.result(), best, n, Math.round(dur * 10) / 10, tl)
  } finally { URL.revokeObjectURL(url); v.removeAttribute('src'); v.load() }
}

async function scanPhotos(files: File[], conf: number, onProgress?: (p: number) => void): Promise<TreeScanResponse> {
  const all: Track[] = [], tl: { t: number; visible: number }[] = []
  let best: string | null = null, top = -1
  for (const [i, f] of files.entries()) {
    const im = await createImageBitmap(f, { imageOrientation: 'from-image' }), c = draw(im, im.width, im.height, 1600)
    im.close()
    const ctr = new Counter(1), pairs = ctr.update(await runModel('agac_yolo11n_640', 640, c, c.width, c.height, conf), STILL, i, cropper(c), c.width, c.height)
    const vis = pairs.filter(([k]) => KOK.has(Counter.cls(k))).length
    for (const [k] of pairs) { k.id = all.length + 1; all.push(k) }
    tl.push({ t: i, visible: vis })
    if (vis > top) { top = vis; best = annotate(c, pairs, 1) }
    onProgress?.((i + 1) / files.length)
  }
  return finish('photos', all, best, files.length, 0, tl)
}

export function scanOnDevice(files: File[], conf: number, onProgress?: (p: number) => void): Promise<TreeScanResponse> {
  const isVideo = (f: File) => f.type.startsWith('video/') || /\.(mp4|mov|m4v|webm|3gp|mkv)$/i.test(f.name)
  if (!files.some(isVideo)) return files.length > 20 ? Promise.reject(new Error('En çok 20 fotoğraf seçin')) : scanPhotos(files, conf, onProgress)
  return files.length > 1 ? Promise.reject(new Error('Bir seferde tek video seçin')) : scanVideo(files[0], conf, onProgress)
}
