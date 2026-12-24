import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { toast } from '../components/Toast'
import { canListen, hush, listen, say } from '../lib/speech'
import { api, type AskResponse } from '../api'

type Src = AskResponse['sources'][number]

/** **kalın** yazıyı ve [n] kaynak numaralarını işler; numaranın üzerine gelince kaynak adı görünür. */
function Rich({ text, sources = [] }: { text: string; sources?: Src[] }) {
  return <>{text.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((p, i) => {
    if (p.startsWith('**') && p.endsWith('**')) return <b key={i}>{p.slice(2, -2)}</b>
    const m = /^\[(\d+)\]$/.exec(p)
    const s = m && sources.find(x => x.id === Number(m[1]))
    return s ? <span key={i} className="cite" title={`${s.title} – ${s.heading}`}>{p}</span> : p
  })}</>
}

type Msg = { role: 'user' | 'bot'; text: string; res?: AskResponse }
const QUICK = ["Düzce'de kahverengi kokarca var mı?", 'Samuray arısı ne işe yarar?', 'Kahverengi kokarcayı nasıl tanırım?', 'Tuzak nereye asılmalı?',
  'Fındıkta zarar oranı nasıl hesaplanır?', 'Evime giren kokarcaları ne yapmalıyım?', 'Rhaphigaster nebulosa zararlı mı?']

export default function Assistant() {
  const loc = useLocation() as { state?: { context?: string } }
  const [ctx, setCtx] = useState(loc.state?.context ?? '')
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs])

  useEffect(() => () => hush(), [])
  async function talk() {
    hush()
    try { const x = await listen('tr'); if (x) await ask(x, true); else toast('Bir şey duyulmadı') } catch (e) { toast((e as Error).message) }
  }
  /** Kaynak numaraları ve biçim işaretleri okunmaz */
  const read = (x: string) => say(x.replace(/\[\d+\]|\*\*|^[#>-]+\s*/gm, ''), 'tr').then(ok => { if (!ok) toast('Bu cihazda Türkçe sesli okuma yok') })
  async function ask(text: string, aloud = false) {
    if (!text.trim()) return
    setMsgs(m => [...m, { role: 'user', text }]); setQ(''); setBusy(true)
    try {
      const r = await api.ask(text, ctx || undefined)
      setMsgs(m => [...m, { role: 'bot', text: r.answer, res: r }]); if (aloud) void read(r.answer)
    } catch (e) { setMsgs(m => [...m, { role: 'bot', text: 'Hata: ' + (e as Error).message }]) } finally { setBusy(false) }
  }

  return (
    <>
      <h1>Mücadele asistanı</h1>
      <p className="lead">Sorularınızı Fındık Araştırma Enstitüsü ve Bakanlık kaynaklarından derlenen bilgi tabanına dayanarak cevaplar
        ve cevaptaki [1] gibi numaralarla kaynak gösterir (üzerine gelince kaynağın adı görünür). İlaç ve doz önerisi vermez; bunun için il/ilçe tarım müdürlüğüne danışın.</p>
      <div className="split">
        <div className="card">
          <div className="chat">
            {msgs.length === 0 && <p className="muted">Bir soru yazın ya da sağdaki hazır sorulardan birini seçin.</p>}
            {msgs.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                <Rich text={m.text} sources={m.res?.sources} />
                {m.role === 'bot' && <div><button className="btn ghost sm" onClick={() => void read(m.text)}>🔊 Sesli oku</button></div>}
              </div>))}
            {busy && <div className="msg bot"><span className="spinner" /> Düşünüyor…</div>}
            <div ref={end} />
          </div>
          <form className="row" style={{ marginTop: '.8rem' }} onSubmit={e => { e.preventDefault(); ask(q) }}>
            <input type="text" style={{ flex: 1 }} value={q} onChange={e => setQ(e.target.value)} placeholder="Sorunuzu yazın…" />
            {canListen() && <button type="button" className="btn ghost" disabled={busy} aria-label="Konuşarak sor" title="Konuşarak sor" onClick={() => void talk()}>🎙️</button>}
            <button className="btn" disabled={busy}>Sor</button>
          </form>
        </div>
        <div className="grid">
          <div className="card">
            <h3>Hazır sorular</h3>
            <div className="chips">{QUICK.map(x => <button key={x} onClick={() => ask(x)}>{x}</button>)}</div>
          </div>
          <div className="card">
            <h3>Tespit bağlamı</h3>
            <textarea rows={3} style={{ width: '100%' }} value={ctx} onChange={e => setCtx(e.target.value)}
              placeholder="Örn. Tuzakta 18 kahverengi kokarca tespit edildi." />
            <p className="note">Tespit sayfasından "asistana sor" ile gelindiğinde otomatik dolar ve cevaba eklenir.</p>
          </div>
        </div>
      </div>
    </>
  )
}
