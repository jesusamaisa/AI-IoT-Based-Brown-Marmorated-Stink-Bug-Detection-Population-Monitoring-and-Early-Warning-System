/** Yapışkan tuzağın bakım durumu. Projedeki 523 tuzak karesinde böcekler görüntünün ortanca %12'sini, en çok %28'ini kaplıyor
 *  (outputs/trapcare.json). %20 ve %12 sınırları bu dağılıma göre konmuş örneklerdir; tuzak üreticisinin önerisi önceliklidir. */
import { LIMITS, type Quality } from './quality'
export const FULL = 0.2, HALF = 0.12, FLAT = 12
type B = { x1: number; y1: number; x2: number; y2: number }
/** Kutuların birleşik alanı (üst üste binen bir kez), görüntü alanına oran */
export function covered(b: B[], w: number, h: number): number {
  const W = 200, H = 150, m = new Uint8Array(W * H)
  for (const q of b) for (let y = Math.max(0, Math.floor(q.y1 / h * H)); y < Math.min(H, Math.ceil(q.y2 / h * H)); y++)
    m.fill(1, y * W + Math.max(0, Math.floor(q.x1 / w * W)), y * W + Math.min(W, Math.ceil(q.x2 / w * W)))
  return m.reduce((a, x) => a + x, 0) / m.length
}
export type Care = { level: 'düşük' | 'orta' | 'yüksek'; title: string; text: string; fill: number }
export function trapCare(q: Quality, fill: number): Care {
  const p = `%${Math.round(fill * 100)}`
  if (q.bright < LIMITS.bright) return { level: 'orta', fill, title: 'Görüntü karanlık', text: 'Tuzağın durumu anlaşılmıyor. Gün ışığında yeniden çekin.' }
  if (q.std < FLAT) return { level: 'yüksek', fill, title: 'Tuzak ya da mercek örtülü olabilir', text: 'Görüntüde neredeyse hiç ayrıntı yok. Merceği silin, tuzağın üstünü açın.' }
  if (fill >= FULL) return { level: 'yüksek', fill, title: 'Tuzak dolu: levhayı değiştirin', text: `Böcekler görüntünün ${p} kadarını kaplıyor. Yapışkan yüzey azaldıkça yeni gelen böcek yakalanmayabilir.` }
  if (fill >= HALF) return { level: 'orta', fill, title: 'Tuzak dolmaya başladı', text: `Böcekler görüntünün ${p} kadarını kaplıyor. Bir sonraki kontrolde levhayı değiştirmeyi planlayın.` }
  return { level: 'düşük', fill, title: 'Tuzak temiz', text: `Böcekler görüntünün ${p} kadarını kaplıyor.` }
}
