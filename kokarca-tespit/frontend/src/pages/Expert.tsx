import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from '../components/Toast'
import { call, getUser } from '../lib/account'
import { delAsk, getAsks, refreshAsks, type Ask } from '../lib/expert'
import { online } from '../lib/net'
import { CLS, TR } from '../lib/track'

const NAME: Record<string, string> = { ...TR, 'anlaşılmıyor': 'Fotoğraftan anlaşılmıyor' }
type Q = { id: number; created: string; crop: string; guess: string; conf: number; note: string }

function Queue() {
  const [q, setQ] = useState<{ items: Q[]; answered: number; agreed: number } | null>(null), [err, setErr] = useState(''), [note, setNote] = useState('')
  const load = useCallback(() => call<{ items: Q[]; answered: number; agreed: number }>('/api/uzman/kuyruk').then(setQ).catch(e => setErr((e as Error).message)), [])
  useEffect(() => { void load() }, [load])
  const x = q?.items[0]
  async function answer(cls: string) {
    if (!x) return
    try { await call(`/api/uzman/${x.id}`, { cls, note }); setNote(''); await load(); toast('Cevap gönderildi') } catch (e) { setErr((e as Error).message) }
  }
  return <div className="card"><h2>Uzman paneli</h2>{err && <div className="alert yüksek">{err}</div>}
    {q && <p className="note">{q.items.length} soru bekliyor · {q.answered} cevap verildi{q.answered > 0 && `, modelin tahmini ${q.agreed} kez doğru bulundu`}</p>}
    {!x ? <p className="muted">Bekleyen soru yok.</p> : <>
      <img className="result-img" src={x.crop} alt="sorulan böcek" style={{ maxWidth: 420 }} />
      <p>Modelin tahmini: <b>{NAME[x.guess]}</b> (%{Math.round(x.conf * 100)}){x.note && <><br />Not: {x.note}</>}</p>
      <textarea rows={2} maxLength={500} style={{ width: '100%' }} placeholder="Açıklama (isteğe bağlı)" value={note} onChange={e => setNote(e.target.value)} />
      <div className="chips" style={{ marginTop: '.6rem' }}>{[...CLS, 'anlaşılmıyor'].map(c => <button key={c} onClick={() => void answer(c)}>{NAME[c]}</button>)}</div></>}
  </div>
}
export default function Expert() {
  const [asks, setAsks] = useState<Ask[]>(getAsks()), me = getUser()
  useEffect(() => { refreshAsks().then(() => setAsks(getAsks())).catch(() => {}) }, [])
  return <>
    <h1>Uzman görüşü</h1>
    <p className="lead">Uygulamanın türünden emin olamadığı böceği bir ziraat uzmanına sorun. Soru, bağlandığınız sunucudaki uzman hesabına gider.</p>
    <div className="split"><div className="grid">
      {me?.role === 'uzman' && online() && <Queue />}
      <div className="card"><h2>Sorularım</h2>
        {asks.length === 0 ? <p className="muted">Henüz soru yok. <Link to="/agac-tara">Ağaç tara</Link> sayfasında böceğin altındaki “Uzmana sor” düğmesine basın.</p>
          : <div className="crops">{asks.map(a => <figure key={a.id}><img src={a.crop} alt="" />
            <figcaption>{a.answer ? <><b>{NAME[a.answer.cls]}</b>{a.answer.note && <> · {a.answer.note}</>}<br /><span className="note">Cevaplayan: {a.answer.expert ?? 'uzman'}</span></>
              : a.code ? 'Cevap bekleniyor' : 'Gönderilmedi: sunucuya bağlanınca gidecek'}<br /><span className="note">Modelin tahmini: {NAME[a.guess]}</span></figcaption>
            <button className="btn ghost" onClick={() => { delAsk(a.id); setAsks(getAsks()) }}>Listeden sil</button></figure>)}</div>}</div>
    </div>
      <div className="card"><h3>Nasıl çalışır?</h3><ul className="tips"><li>Yalnızca böceğin kırpılmış fotoğrafı, modelin tahmini ve güveni gönderilir. Bahçe adı ve konum gönderilmez.</li>
        <li>İnternet yoksa soru bu cihazda bekler.</li><li>Uzman yetkisini sunucunun sahibi verir: <code>python -m backend.hesap uzman ad</code></li>
        <li>Projede henüz görevli bir uzman yoktur; panel, bir ziraat mühendisiyle çalışıldığında kullanılmak üzere hazırdır.</li></ul></div></div></>
}
