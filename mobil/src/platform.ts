/** Çalışma modu (sunucu / çevrimdışı) ve kalıcı uygulama ayarları. */
import { Capacitor } from '@capacitor/core'

export const isNative = Capacitor.isNativePlatform()
export type Mode = 'server' | 'offline'

const K = { server: 'kokarca.server', forceOffline: 'kokarca.forceOffline', fast: 'kokarca.fastModel' }

/** Sunucu adresi. Web'de boş = aynı kaynak (göreli /api). Uygulamada boş = sunucu yok. */
export function getServer(): string {
  return (localStorage.getItem(K.server) ?? import.meta.env.VITE_API_URL ?? '').trim().replace(/\/+$/, '')
}
export function setServer(url: string) { localStorage.setItem(K.server, url.trim().replace(/\/+$/, '')) }
export const getForceOffline = () => localStorage.getItem(K.forceOffline) === '1'
export const setForceOffline = (v: boolean) => localStorage.setItem(K.forceOffline, v ? '1' : '0')
/** Cihazda hızlı (küçük) model mi, hassas (yeniden eğitilen) model mi */
export const getFastModel = () => localStorage.getItem(K.fast) === '1'
export const setFastModel = (v: boolean) => localStorage.setItem(K.fast, v ? '1' : '0')
/** Telefondaki tuzak modeli; eşikler doğrulama karelerinde seçildi (ana proje: outputs/trap_compare.json, phone). */
export const trapModel = () => getFastModel()
  ? { name: 'yolo11n_all_640', size: 640, conf: 0.65 }
  : { name: 'tuzak2_yolo11s_640', size: 640, conf: 0.15 }

let mode: Mode = 'offline'
const subs = new Set<(m: Mode) => void>()
export const getMode = () => mode
export function setMode(m: Mode) { if (m !== mode) { mode = m; subs.forEach(f => f(m)) } }
export function onMode(f: (m: Mode) => void) { subs.add(f); return () => { subs.delete(f) } }

/** API kökü: sunucu modunda sunucu adresi (+ /api/...), çevrimdışında kullanılmaz. */
export const apiBase = () => getServer()

/** Sunucu adresi verilmiş ve /api/health yanıt veriyorsa sunucu modu. */
export async function probe(timeoutMs = 3500): Promise<Mode> {
  if (getForceOffline()) { setMode('offline'); return 'offline' }
  const base = getServer()
  if (isNative && !base) { setMode('offline'); return 'offline' }
  try {
    const ctl = new AbortController()
    const t = setTimeout(() => ctl.abort(), timeoutMs)
    const r = await fetch(`${base}/api/health`, { signal: ctl.signal, cache: 'no-store' })
    clearTimeout(t)
    const ok = r.ok && (await r.json()).ok === true
    setMode(ok ? 'server' : 'offline')
  } catch { setMode('offline') }
  return mode
}

/** Uygulamaya gömülü dosyaların adresi (public/ altı). */
export const local = (path: string) => '/' + path.replace(/^\/+/, '')
