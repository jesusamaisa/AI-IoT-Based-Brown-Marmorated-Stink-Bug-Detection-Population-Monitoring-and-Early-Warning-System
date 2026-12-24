import { useEffect, useState } from 'react'

type T = { id: number; text: string; undo?: () => unknown }
let push: ((t: T) => void) | null = null
/** Altta kısa bilgi; undo verilirse 8 saniye "Geri al" düğmesi çıkar. */
export const toast = (text: string, undo?: () => unknown) => push?.({ id: Date.now(), text, undo })

export default function Toasts() {
  const [t, setT] = useState<T | null>(null)
  useEffect(() => { push = setT; return () => { push = null } }, [])
  useEffect(() => { if (!t) return; const h = setTimeout(() => setT(null), t.undo ? 8000 : 3500); return () => clearTimeout(h) }, [t])
  if (!t) return null
  return <div className="toast" role="status" key={t.id}><span>{t.text}</span>
    {t.undo && <button onClick={() => { const u = t.undo; setT(null); void u?.() }}>Geri al</button>}</div>
}
