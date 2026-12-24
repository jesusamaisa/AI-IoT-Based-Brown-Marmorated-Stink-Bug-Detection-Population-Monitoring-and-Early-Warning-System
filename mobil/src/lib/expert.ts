/** Uzmana sor: soru önce bu cihazda durur, sunucu varsa gönderilir; cevap gelince burada görünür. */
import { call } from './account'
import { online } from './net'

export type Ask = { id: number; when: string; crop: string; guess: string; conf: number; note: string; code: string | null; answer: { cls: string; note: string; expert: string | null } | null }
const K = 'kokarca.sorular', MAX = 25
export const getAsks = (): Ask[] => { try { return JSON.parse(localStorage.getItem(K) ?? '[]') as Ask[] } catch { return [] } }
const save = (a: Ask[]) => localStorage.setItem(K, JSON.stringify(a))
export const delAsk = (id: number) => save(getAsks().filter(a => a.id !== id))

/** true: gönderildi, false: sunucu yok, cihazda bekliyor */
export async function ask(crop: string, guess: string, conf: number, note = ''): Promise<boolean> {
  const list = getAsks()
  if (list.length >= MAX) throw new Error('En çok 25 soru saklanır. Eski sorulardan birini silin.')
  const a: Ask = { id: Date.now(), when: new Date().toISOString(), crop, guess, conf: Math.round(conf * 1000) / 1000, note, code: null, answer: null }
  try { save([a, ...list]) } catch { throw new Error('Cihazda yer kalmadı. Eski sorulardan birini silin.') }
  await refreshAsks()
  return getAsks().find(x => x.id === a.id)?.code !== null
}
let running: Promise<void> | null = null
/** Bekleyenleri gönder, cevapları al. Sunucu yoksa bir şey yapmaz. Aynı anda iki kez çalışmaz (soru iki kez gitmesin). */
export const refreshAsks = () => running ??= work().finally(() => { running = null })
async function work() {
  if (!online()) return
  for (const a of getAsks()) if (!a.code) {
    const r = await call<{ code: string }>('/api/uzman/sor', { crop: a.crop, guess: a.guess, conf: a.conf, note: a.note }).catch(() => null)
    if (r) save(getAsks().map(x => x.id === a.id ? { ...x, code: r.code } : x))
  }
  const open = getAsks().filter(a => a.code && !a.answer)
  if (!open.length) return
  const r = await call<{ code: string; cls: string; note: string; expert: string | null }[]>(`/api/uzman/cevap?codes=${open.map(a => a.code).join(',')}`).catch(() => [])
  if (r.length) save(getAsks().map(a => { const q = r.find(x => x.code === a.code); return q ? { ...a, answer: { cls: q.cls, note: q.note, expert: q.expert } } : a }))
}
