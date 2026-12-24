import { useState } from 'react'
import { shareFile } from '../lib/device'
import { shareImage } from '../lib/shareImage'
import { toast } from './Toast'

/** Kutulu görseli sayılarla birlikte paylaşır; tarayıcı desteklemiyorsa indirir. */
export default function ShareButton({ image, title, line }: { image: string; title: string; line: string }) {
  const [busy, setBusy] = useState(false)
  async function go() {
    setBusy(true)
    try {
      const r = await shareFile('kokarca_sonucu.jpg', await shareImage(image, title, line), `${title}. ${line}`)
      if (r === 'indirildi') toast('Bu tarayıcıda paylaşma yok, görsel indirildi')
    } catch (e) { toast(`Paylaşılamadı: ${(e as Error).message}`) } finally { setBusy(false) }
  }
  return <button className="btn ghost" disabled={busy} onClick={go}>{busy ? 'Hazırlanıyor…' : 'Sonucu paylaş'}</button>
}
