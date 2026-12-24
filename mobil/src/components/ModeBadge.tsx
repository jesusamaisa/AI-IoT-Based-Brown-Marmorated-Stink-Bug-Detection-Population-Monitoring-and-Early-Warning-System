import { useEffect, useState } from 'react'
import { getMode, onMode, type Mode } from '../platform'

/** Sunucu / Çevrimdışı rozeti; mod değişince kendini günceller. */
export default function ModeBadge() {
  const [m, setM] = useState<Mode>(getMode())
  useEffect(() => onMode(setM), [])
  return <span className={`mode-badge ${m}`} title={m === 'server' ? 'Sunucuya bağlı: tüm özellikler' : 'Çevrimdışı: tespit telefonda, veriler uygulamada'}>
    {m === 'server' ? 'Sunucu' : 'Çevrimdışı'}</span>
}
