/** Çekim kalitesi: bulanık, karanlık, uzak. Eşikler src/kokarca/quality.py ile doğrulama fotoğraflarında seçildi,
 *  test fotoğraflarında ölçüldü (outputs/quality_results.json). Ölçüm telefonda/tarayıcıda yapılır, fotoğraf bir yere gönderilmez. */
export const LIMITS = { sharp: 8, bright: 30, size: 0.08 }
export type Quality = { sharp: number; bright: number; std: number }

export function measure(src: CanvasImageSource, w: number, h: number): Quality {
  const k = 640 / Math.max(w, h), W = Math.max(3, Math.round(w * k)), H = Math.max(3, Math.round(h * k))
  // tarayıcı küçültmesi büyük oranlarda örtüşme yapar; yarıya indirerek yaklaşılır (cv2 INTER_AREA'ya yakın)
  let cur = src, cw = w, ch = h
  while (cw > 2 * W) {
    const c = document.createElement('canvas'); c.width = Math.round(cw / 2); c.height = Math.round(ch / 2)
    const g = c.getContext('2d')!; g.imageSmoothingQuality = 'high'; g.drawImage(cur, 0, 0, c.width, c.height)
    cur = c; cw = c.width; ch = c.height
  }
  const c = document.createElement('canvas'); c.width = W; c.height = H
  const g = c.getContext('2d', { willReadFrequently: true })!; g.imageSmoothingQuality = 'high'; g.drawImage(cur, 0, 0, W, H)
  const d = g.getImageData(0, 0, W, H).data, y = new Float32Array(W * H)
  let sum = 0
  for (let i = 0; i < y.length; i++) { y[i] = 0.299 * d[4 * i] + 0.587 * d[4 * i + 1] + 0.114 * d[4 * i + 2]; sum += y[i] }
  let s = 0, s2 = 0, n = 0
  for (let r = 1; r < H - 1; r++) for (let q = 1; q < W - 1; q++) {
    const i = r * W + q, l = y[i - 1] + y[i + 1] + y[i - W] + y[i + W] - 4 * y[i]
    s += l; s2 += l * l; n++
  }
  const mean = sum / y.length; let v = 0
  for (const x of y) v += (x - mean) ** 2
  return { sharp: s2 / n - (s / n) ** 2, bright: mean, std: Math.sqrt(v / y.length) }
}

export async function photoQuality(f: Blob): Promise<Quality> {
  const im = await createImageBitmap(f, { imageOrientation: 'from-image' })
  try { return measure(im, im.width, im.height) } finally { im.close() }
}

/** Videonun %20, %50 ve %80'indeki karelerin ortancası. */
async function videoQuality(f: File): Promise<Quality> {
  const v = document.createElement('video'), url = URL.createObjectURL(f)
  const wait = (ev: string) => new Promise<void>((ok, no) => {
    const t = setTimeout(() => no(new Error(ev)), 6000)
    v.addEventListener(ev, () => { clearTimeout(t); ok() }, { once: true })
    v.addEventListener('error', () => { clearTimeout(t); no(new Error('video')) }, { once: true })
  })
  try {
    v.muted = true; v.playsInline = true; v.preload = 'auto'
    const ready = wait('loadeddata'); v.src = url; await ready
    const dur = Number.isFinite(v.duration) ? v.duration : 1, q: Quality[] = []
    for (const p of [0.2, 0.5, 0.8]) { const s = wait('seeked'); v.currentTime = Math.max(0.001, p * dur); await s; q.push(measure(v, v.videoWidth, v.videoHeight)) }
    const mid = (x: number[]) => x.sort((a, b) => a - b)[1]
    return { sharp: mid(q.map(x => x.sharp)), bright: mid(q.map(x => x.bright)), std: mid(q.map(x => x.std)) }
  } finally { URL.revokeObjectURL(url); v.removeAttribute('src'); v.load() }
}

/** Kullanıcıya gösterilecek uyarılar. Dosya açılamazsa uyarı verilmez (tespit yine çalışır). */
export async function checkFiles(files: File[]): Promise<string[]> {
  const bad = { dark: 0, blur: 0 }, video = files.length === 1 && (files[0].type.startsWith('video/') || /\.(mp4|mov|m4v|webm|3gp|mkv|avi)$/i.test(files[0].name))
  for (const f of files) {
    const q = await (video ? videoQuality(f) : photoQuality(f)).catch(() => null)
    if (!q) continue
    if (q.bright < LIMITS.bright) bad.dark++        // karanlıkta netlik de düşük çıkar; asıl nedeni söyle
    else if (q.sharp < LIMITS.sharp) bad.blur++
  }
  const which = video ? 'Video' : files.length > 1 ? null : 'Fotoğraf', out: string[] = []
  if (bad.dark) out.push(`${which ?? `${bad.dark} fotoğraf`} çok karanlık. Gün ışığında ya da flaşla yeniden çekin.`)
  if (bad.blur) out.push(`${which ?? `${bad.blur} fotoğraf`} bulanık. Telefonu sabit tutun, böceğe dokunup netleyin ve yeniden çekin.`)
  return out
}

/** Bulunan böceklerin ortancası küçükse "yaklaşın" uyarısı. sizes: kutu kenarı / görüntünün uzun kenarı. */
export function tooSmall(sizes: (number | undefined)[]): string | null {
  const s = sizes.filter((x): x is number => typeof x === 'number' && x > 0).sort((a, b) => a - b)
  return s.length && s[Math.floor(s.length / 2)] < LIMITS.size
    ? 'Böcekler görüntüde küçük. Biraz daha yaklaşın (30–60 cm): bu uzaklıkta böceklerin önemli bir bölümü gözden kaçabilir.' : null
}
