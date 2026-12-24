/** Cihazda (çevrimdışı) kokarca tespiti: YOLO11 ONNX + onnxruntime-web (WASM).
 *  Ana projedeki kokarca.infer ile aynı çıktı şeklini (DetectResponse) üretir. */
import * as ort from 'onnxruntime-web/wasm'
import type { DetectResponse, Detection } from '../api'
import { TR, type Box } from '../lib/track'
import { registerPlugin } from '@capacitor/core'
import { isNative, local, trapModel } from '../platform'

const CLASSES = ['halyomorpha_halys', 'palomena_prasina', 'nezara_viridula', 'diger_bocek'] as const
const KOKARCA = new Set(['halyomorpha_halys', 'palomena_prasina', 'nezara_viridula'])
const COLORS: Record<string, string> = {
  halyomorpha_halys: '#ff8c00', palomena_prasina: '#3cc83c', nezara_viridula: '#00c8c8', diger_bocek: '#c83cc8',
}
const ALERT = { warn: 10, action: 25 } // config.yaml alert.weekly_new_warn / weekly_new_action

ort.env.wasm.numThreads = 1 // WebView'de SharedArrayBuffer (çoklu iş parçacığı) yok

type NativeModel = {
  hazirla(o: { model: string }): Promise<{ threads: number }>
  calistir(o: { model: string; size: number; conf: number; jpeg: string }): Promise<{ kutular: number[]; ms: number }>
}
/** Android'de ModelPlugin.java: aynı ONNX dosyası, telefonun işlemcisinde çok çekirdekle */
const Native = registerPlugin<NativeModel>('Model')
let nativeOk = isNative
/** Son çalıştırmada modelin süresi (ms) ve hangi motorla çalıştığı */
export const lastRun = { ms: 0, engine: '' }

const sessions = new Map<string, Promise<ort.InferenceSession>>()
function session(name: string) {
  if (!sessions.has(name)) {
    sessions.set(name, ort.InferenceSession.create(local(`models/${name}.onnx`), {
      executionProviders: ['wasm'], graphOptimizationLevel: 'all',
    }).catch(e => { sessions.delete(name); throw e }))
  }
  return sessions.get(name)!
}
/** Modeli arka planda önceden yükle (ilk tespit beklemesin). */
export function warmup(name = trapModel().name) { (isNative ? Native.hazirla({ model: name }) : session(name)).catch(() => {}) }

async function toBitmap(src: Blob): Promise<ImageBitmap> {
  return createImageBitmap(src, { imageOrientation: 'from-image' } as ImageBitmapOptions)
}

function letterbox(img: CanvasImageSource, iw: number, ih: number, S: number) {
  const r = Math.min(S / iw, S / ih)
  const w = Math.round(iw * r), h = Math.round(ih * r)
  const px = Math.floor((S - w) / 2), py = Math.floor((S - h) / 2)
  const c = new OffscreenCanvas(S, S)
  const g = c.getContext('2d', { willReadFrequently: true })!
  g.fillStyle = 'rgb(114,114,114)'; g.fillRect(0, 0, S, S)
  g.imageSmoothingQuality = 'medium'
  g.drawImage(img, px, py, w, h)
  return { c, g, r, px, py }
}
function toTensor(g: OffscreenCanvasRenderingContext2D, S: number) {
  const d = g.getImageData(0, 0, S, S).data, n = S * S, t = new Float32Array(3 * n)
  for (let i = 0; i < n; i++) {
    t[i] = d[i * 4] / 255; t[n + i] = d[i * 4 + 1] / 255; t[2 * n + i] = d[i * 4 + 2] / 255
  }
  return new ort.Tensor('float32', t, [1, 3, S, S])
}
async function toJpeg(c: OffscreenCanvas): Promise<string> {
  const b = await c.convertToBlob({ type: 'image/jpeg', quality: 0.95 })
  return new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1]); r.onerror = () => no(new Error('kare hazırlanamadı')); r.readAsDataURL(b) })
}

const iou = (a: Box, b: Box) => {
  const w = Math.max(0, Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1)), h = Math.max(0, Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1))
  const i = w * h
  return i / ((a.x2 - a.x1) * (a.y2 - a.y1) + (b.x2 - b.x1) * (b.y2 - b.y1) - i + 1e-9)
}
function nms(boxes: Box[], thr = 0.7, max = 300): Box[] {
  boxes.sort((a, b) => b.s - a.s)
  const keep: Box[] = []
  for (const b of boxes) {
    if (keep.every(k => k.c !== b.c || iou(k, b) < thr)) keep.push(b)
    if (keep.length >= max) break
  }
  return keep
}

function render(img: ImageBitmap, dets: Detection[], maxW = 1600): string {
  const s = Math.min(1, maxW / img.width)
  const c = document.createElement('canvas')
  c.width = Math.round(img.width * s); c.height = Math.round(img.height * s)
  const g = c.getContext('2d')!
  g.drawImage(img, 0, 0, c.width, c.height)
  const th = Math.max(2, Math.round(c.width / 600))
  g.lineWidth = th; g.font = `bold ${Math.max(12, th * 6)}px sans-serif`
  for (const d of dets) {
    g.strokeStyle = COLORS[d.cls] ?? '#f00'
    g.strokeRect(d.x1 * s, d.y1 * s, (d.x2 - d.x1) * s, (d.y2 - d.y1) * s)
    if (d.cls !== 'diger_bocek') {
      const txt = `${d.label_tr} ${(d.det_conf * 100).toFixed(0)}%`
      const tw = g.measureText(txt).width + 6, tH = Math.max(14, th * 7)
      g.fillStyle = COLORS[d.cls]; g.fillRect(d.x1 * s, Math.max(0, d.y1 * s - tH), tw, tH)
      g.fillStyle = '#000'; g.fillText(txt, d.x1 * s + 3, Math.max(tH - 3, d.y1 * s - 3))
    }
  }
  return c.toDataURL('image/jpeg', 0.85)
}

function summarize(dets: Detection[]) {
  const counts: Record<string, number> = Object.fromEntries(CLASSES.map(c => [c, 0]))
  for (const d of dets) counts[d.cls] = (counts[d.cls] ?? 0) + 1
  const n = counts.halyomorpha_halys
  const [alert_level, advice] =
    n >= ALERT.action ? ['yüksek', 'Tuzakta yoğun kahverengi kokarca var. Bölgenizdeki il/ilçe tarım müdürlüğüne bildirin; ilaçlama kararını uzman önerisi ve hasat öncesi bekleme süresine göre verin.']
    : n >= ALERT.warn ? ['orta', 'Kahverengi kokarca sayısı artıyor. Tuzağı 2-3 günde bir kontrol edin, bahçe kenarı ve çit bitkilerini gözden geçirin.']
    : n > 0 ? ['düşük', 'Az sayıda kahverengi kokarca var. Haftalık izlemeye devam edin.']
    : ['yok', 'Kahverengi kokarca tespit edilmedi.']
  return {
    counts, counts_tr: Object.fromEntries(Object.entries(counts).map(([k, v]) => [TR[k], v])),
    kokarca_total: CLASSES.filter(c => KOKARCA.has(c)).reduce((a, c) => a + counts[c], 0), alert_level, advice,
  }
}

/** ONNX modelini çalıştırır; kutular verilen görüntünün pikselindedir. */
export async function runModel(name: string, S: number, img: CanvasImageSource, iw: number, ih: number, conf: number): Promise<Box[]> {
  const { c: canvas, g, r, px, py } = letterbox(img, iw, ih, S), cand: Box[] = []
  const clamp = (v: number, m: number) => Math.min(m, Math.max(0, v))
  const add = (cx: number, cy: number, w: number, h: number, c: number, s: number) => cand.push({
    x1: clamp((cx - w / 2 - px) / r, iw), y1: clamp((cy - h / 2 - py) / r, ih),
    x2: clamp((cx + w / 2 - px) / r, iw), y2: clamp((cy + h / 2 - py) / r, ih), c, s })
  if (nativeOk) {
    try {
      const { kutular: k, ms } = await Native.calistir({ model: name, size: S, conf, jpeg: await toJpeg(canvas) })
      for (let i = 0; i < k.length; i += 6) add(k[i], k[i + 1], k[i + 2], k[i + 3], k[i + 4], k[i + 5])
      lastRun.ms = ms; lastRun.engine = 'telefon işlemcisi'
      return nms(cand)
    } catch (e) { console.warn('Telefon motoru çalışmadı, WASM kullanılacak:', e); nativeOk = false; cand.length = 0 }
  }
  const sess = await session(name), tensor = toTensor(g, S), t0 = performance.now()
  const out = (await sess.run({ [sess.inputNames[0]]: tensor }))[sess.outputNames[0]]
  lastRun.ms = performance.now() - t0; lastRun.engine = 'WASM'
  const [, ch, N] = out.dims as number[]
  const o = out.data as Float32Array
  for (let i = 0; i < N; i++) {
    let c = 0, s = o[4 * N + i]
    for (let k = 1; k < ch - 4; k++) { const v = o[(4 + k) * N + i]; if (v > s) { s = v; c = k } }
    if (s >= conf) add(o[i], o[N + i], o[2 * N + i], o[3 * N + i], c, s)
  }
  return nms(cand)
}

export async function detectOnDevice(src: Blob, picked?: number): Promise<DetectResponse> {
  const t0 = performance.now()
  const { name, size: S, conf: def } = trapModel(), conf = picked ?? def
  const img = await toBitmap(src)
  const t1 = performance.now()
  const boxes = await runModel(name, S, img, img.width, img.height, conf)
  const detMs = performance.now() - t1
  const dets: Detection[] = boxes.map(b => {
    const cls = CLASSES[b.c]
    return { x1: b.x1, y1: b.y1, x2: b.x2, y2: b.y2, det_class: cls, det_conf: b.s, species: null, species_conf: null,
      species_top3: [], cls, label_tr: TR[cls] }
  })
  const image = render(img, dets)
  const res: DetectResponse = {
    detections: dets, summary: summarize(dets),
    info: { det_ms: Math.round(detMs), total_ms: Math.round(performance.now() - t0), model: `${name} (cihazda)`,
      classifier: null, sahi: false, imgsz: S },
    width: img.width, height: img.height, image,
  }
  img.close()
  return res
}
