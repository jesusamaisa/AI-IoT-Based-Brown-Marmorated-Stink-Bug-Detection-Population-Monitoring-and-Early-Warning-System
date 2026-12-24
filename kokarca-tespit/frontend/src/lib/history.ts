/** Geçmiş: bu cihazda yapılan son tespitlerin küçük resmi ve sayıları. Fotoğrafın aslı saklanmaz. */
export type Hist = { id: number; when: string; kind: 'tespit' | 'ağaç'; halys: number; green: number; other: number; eggs: number; thumb: string; src: string }
const KEY = 'kokarca.gecmis', MAX = 40
export const getHistory = (): Hist[] => { try { return JSON.parse(localStorage.getItem(KEY) ?? '[]') as Hist[] } catch { return [] } }
export function setHistory(h: Hist[]) {
  let list = h.slice(0, MAX)
  for (;;) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); return } catch {
      if (!list.length) return
      list = list.slice(0, Math.floor(list.length * 0.7)) // yer kalmadıysa en eskiler gider
    }
  }
}
async function thumb(url: string): Promise<string> {
  const im = new Image(); im.src = url; await im.decode()
  const k = Math.min(1, 320 / Math.max(im.width, im.height)), c = document.createElement('canvas')
  c.width = Math.round(im.width * k); c.height = Math.round(im.height * k)
  c.getContext('2d')!.drawImage(im, 0, 0, c.width, c.height)
  return c.toDataURL('image/jpeg', 0.7)
}
/** Aynı dosya farklı ayarla yeniden çalıştırılırsa eski satırın yerine geçer. */
export async function addHistory(h: Omit<Hist, 'id' | 'when' | 'thumb'>, image: string | null) {
  const t = image ? await thumb(image).catch(() => '') : ''
  setHistory([{ ...h, id: Date.now(), when: new Date().toISOString(), thumb: t }, ...getHistory().filter(x => x.src !== h.src)])
}
export const fileKey = (fs: File[]) => fs.map(f => `${f.name}-${f.size}-${f.lastModified}`).join('|')
