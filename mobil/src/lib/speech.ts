/** Sesli okuma ve konuşarak yazma. Android'de telefonun kendi sesi (CihazPlugin.java), tarayıcıda tarayıcının sesi. */
import { nativeListen, nativeSay, nativeHush } from './device'
import { getLang } from './i18n'

const K = 'kokarca.ses'
export const getVoice = () => localStorage.getItem(K) !== '0'
export const setVoice = (v: boolean) => { localStorage.setItem(K, v ? '1' : '0'); if (!v) hush() }

/** false: bu cihazda sesli okuma yok */
export async function say(text: string, lang: string = getLang()): Promise<boolean> {
  if (nativeSay) return nativeSay(text, lang)
  if (!('speechSynthesis' in window)) return false
  const u = new SpeechSynthesisUtterance(text)
  u.lang = lang === 'en' ? 'en-US' : 'tr-TR'
  u.voice = speechSynthesis.getVoices().find(v => v.lang.toLowerCase().startsWith(lang)) ?? null
  speechSynthesis.cancel(); speechSynthesis.speak(u)
  return true
}
export function hush() { if (nativeHush) nativeHush(); else if ('speechSynthesis' in window) speechSynthesis.cancel() }

type Rec = { lang: string; start(): void; onresult: ((e: { results: { transcript: string }[][] }) => void) | null; onerror: ((e: { error: string }) => void) | null; onend: (() => void) | null }
const Recognition = () => (window as unknown as Record<string, (new () => Rec) | undefined>).SpeechRecognition ?? (window as unknown as Record<string, (new () => Rec) | undefined>).webkitSpeechRecognition
export const canListen = () => !!nativeListen || !!Recognition()
/** Söyleneni yazıya çevirir; bir şey söylenmezse '' döner. */
export function listen(lang: string = getLang()): Promise<string> {
  if (nativeListen) return nativeListen(lang)
  const R = Recognition()
  if (!R) return Promise.reject(new Error('Bu tarayıcı konuşmayı yazıya çeviremiyor'))
  return new Promise((ok, no) => {
    const r = new R(); let out = ''
    r.lang = lang === 'en' ? 'en-US' : 'tr-TR'
    r.onresult = e => { out = e.results[0][0].transcript }
    r.onerror = e => e.error === 'no-speech' || e.error === 'aborted' ? ok('') : no(new Error(e.error === 'not-allowed' ? 'Mikrofon izni verilmedi' : 'Konuşma tanınamadı'))
    r.onend = () => ok(out); r.start()
  })
}
