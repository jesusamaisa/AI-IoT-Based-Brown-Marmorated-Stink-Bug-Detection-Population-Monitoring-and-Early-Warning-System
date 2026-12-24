import { getBuzz } from './prefs'
/** Dosya kaydetme, paylaşma ve yazdırma: web sürümü. (Mobil uygulamada aynı işlevlerin Android karşılığı var.) */
export const isApp = false

function download(name: string, b: Blob) {
  const a = document.createElement('a'), u = URL.createObjectURL(b)
  a.href = u; a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 5000)
}
/** true: kaydedildi / indirildi, false: vazgeçildi */
export async function saveFile(name: string, data: Blob): Promise<boolean> { download(name, data); return true }

export async function shareFile(name: string, data: Blob, text: string): Promise<'paylaşıldı' | 'indirildi' | 'vazgeçildi'> {
  const f = new File([data], name, { type: data.type })
  if (navigator.canShare?.({ files: [f] })) {
    try { await navigator.share({ files: [f], text }); return 'paylaşıldı' } catch (e) { if ((e as Error).name === 'AbortError') return 'vazgeçildi' }
  }
  download(name, data) // bu tarayıcıda paylaşma penceresi yok
  return 'indirildi'
}
export const printPage = async () => { window.print() }
export const keepAwake = (_on: boolean) => {}
export const buzz = () => { if (getBuzz()) navigator.vibrate?.(60) }
/** Tarayıcıda ses ve konuşma tarayıcının kendisindendir (lib/speech.ts) */
export const nativeSay = null as ((text: string, lang: string) => Promise<boolean>) | null
export const nativeHush = null as (() => void) | null
export const nativeListen = null as ((lang: string) => Promise<string>) | null
