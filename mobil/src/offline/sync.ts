/** Telefon ile sunucu arasında kendiliğinden eşitleme. Yalnızca sizin sunucunuzla konuşur; başka bulut hizmeti yoktur.
 *  İnternet yokken telefon tek başına çalışır, sunucuya bağlanınca eksikler iki yönde tamamlanır. */
import type { Backup } from '../api'
import { call } from '../lib/account'
import { getMode, onMode } from '../platform'
import { applySync, CHANGED, exportSync, type Marks } from './orchard'

const K = { on: 'kokarca.esitle', last: 'kokarca.sonEsitleme' }
export const getSync = () => localStorage.getItem(K.on) === '1'
export const lastSync = () => localStorage.getItem(K.last)
export const setSync = (v: boolean) => { localStorage.setItem(K.on, v ? '1' : '0'); if (v) later(0) }

let running: Promise<number> | null = null
/** Telefona gelen yeni kayıt sayısını döndürür. */
export const syncNow = () => running ??= (async () => {
  const r = await call<{ backup: Backup; marks: Marks }>('/api/sync', await exportSync()), n = applySync(r.backup, r.marks)
  localStorage.setItem(K.last, new Date().toISOString())
  return n
})().finally(() => { running = null })

let timer: ReturnType<typeof setTimeout> | undefined
/** Art arda gelen değişiklikler tek seferde gönderilir; hata olursa bir sonraki değişiklikte yeniden denenir. */
export function later(ms = 3000) {
  clearTimeout(timer)
  if (getSync() && getMode() === 'server') timer = setTimeout(() => { syncNow().then(n => { if (n) window.dispatchEvent(new CustomEvent('kokarca-esitlendi', { detail: n })) }).catch(e => console.warn('Eşitlenemedi:', e)) }, ms)
}
export function startSync() { window.addEventListener(CHANGED, () => later()); onMode(m => { if (m === 'server') later(500) }); later(1500) }
