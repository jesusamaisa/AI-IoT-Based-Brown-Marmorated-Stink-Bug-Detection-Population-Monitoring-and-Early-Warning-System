/** İsteğe bağlı hesap: yalnızca kendi sunucunuzda. Parola saklanmaz, yalnızca sunucunun verdiği oturum anahtarı tutulur. */
import { base } from './net'

export type User = { name: string; role: 'üretici' | 'uzman' }
const K = 'kokarca.hesap'
type Saved = User & { token: string; server: string }
const read = (): Saved | null => { try { return JSON.parse(localStorage.getItem(K) ?? 'null') as Saved | null } catch { return null } }
/** Oturum yalnızca açıldığı sunucuda geçerlidir: adres değişince anahtar başka sunucuya gönderilmez. */
export const getUser = (): User | null => { const s = read(); return s && s.server === base() ? { name: s.name, role: s.role } : null }
export const authHeaders = (): Record<string, string> => { const s = read(); return s && s.server === base() ? { Authorization: `Bearer ${s.token}` } : {} }

export async function call<T>(path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST'): Promise<T> {
  const r = await fetch(base() + path, { method, headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...authHeaders() }, body: body === undefined ? undefined : JSON.stringify(body) })
  if (r.status === 401 && !path.startsWith('/api/hesap/giris')) localStorage.removeItem(K)
  if (!r.ok) {
    const d = await r.json().then(x => (x as { detail?: unknown }).detail, () => null)
    throw new Error(typeof d === 'string' ? d : d ? 'gönderilen bilgi geçersiz' : `sunucu hatası (${r.status})`)
  }
  return r.json() as Promise<T>
}
export async function enter(kind: 'giris' | 'kayit', name: string, password: string): Promise<User> {
  const r = await call<User & { token: string }>(`/api/hesap/${kind}`, { name, password })
  localStorage.setItem(K, JSON.stringify({ ...r, server: base() }))
  return { name: r.name, role: r.role }
}
export async function leave() { await call('/api/hesap/cikis', {}).catch(() => {}); localStorage.removeItem(K) }
/** Uzman yetkisi sonradan verilmiş olabilir */
export async function refreshUser(): Promise<User | null> {
  const s = read()
  if (!s || s.server !== base()) return null
  const u = await call<User | null>('/api/hesap/ben')
  if (u) localStorage.setItem(K, JSON.stringify({ ...s, ...u }))
  return u
}
