/** Dosya kaydetme, paylaşma, yazdırma, titreşim: Android'de kendi eklentimiz (CihazPlugin.java), önizlemede tarayıcı. */
import { registerPlugin } from '@capacitor/core'
import { isNative } from '../platform'
import { getBuzz } from './prefs'

type Cihaz = {
  kaydet(o: { name: string; mime: string; data: string }): Promise<{ ok: boolean }>
  paylas(o: { name: string; mime: string; data: string; text: string }): Promise<void>
  yazdir(o: { name: string }): Promise<void>
  ekranAcik(o: { on: boolean }): Promise<void>
  soyle(o: { text: string; dil: string }): Promise<void>
  sus(): Promise<void>
  dinle(o: { dil: string }): Promise<{ text: string }>
}
const C = registerPlugin<Cihaz>('Cihaz')
export const isApp = true

const b64 = (b: Blob) => new Promise<string>((ok, no) => {
  const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] ?? ''); r.onerror = () => no(new Error('dosya hazırlanamadı')); r.readAsDataURL(b)
})
function download(name: string, b: Blob) {
  const a = document.createElement('a'), u = URL.createObjectURL(b)
  a.href = u; a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 5000)
}
/** Android "nereye kaydedilsin" penceresini açar. true: kaydedildi, false: vazgeçildi */
export async function saveFile(name: string, data: Blob): Promise<boolean> {
  if (!isNative) { download(name, data); return true }
  return (await C.kaydet({ name, mime: data.type, data: await b64(data) })).ok
}
export async function shareFile(name: string, data: Blob, text: string): Promise<'paylaşıldı' | 'indirildi' | 'vazgeçildi'> {
  if (!isNative) { download(name, data); return 'indirildi' }
  await C.paylas({ name, mime: data.type, data: await b64(data), text })
  return 'paylaşıldı'
}
export const printPage = async () => { if (isNative) await C.yazdir({ name: 'Bahçe raporu' }); else window.print() }
/** Uzun taramada ekran kapanmasın */
export const keepAwake = (on: boolean) => { if (isNative) void C.ekranAcik({ on }).catch(() => {}) }
export const buzz = () => { if (isNative && getBuzz()) navigator.vibrate?.(60) }
/** Telefonun kendi sesli okuması ve konuşma tanıması (lib/speech.ts kullanır) */
export const nativeSay = isNative ? (text: string, dil: string) => C.soyle({ text, dil }).then(() => true, () => false) : null
export const nativeHush = isNative ? () => { void C.sus().catch(() => {}) } : null
export const nativeListen = isNative ? (dil: string) => C.dinle({ dil }).then(r => r.text) : null
