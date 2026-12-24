import { useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from '../components/Toast'
import { getHistory, setHistory, type Hist } from '../lib/history'

export default function History() {
  const [list, setList] = useState<Hist[]>(getHistory)
  const save = (h: Hist[]) => { setHistory(h); setList(h) }
  const remove = (ids: number[], msg: string) => { const old = list; save(old.filter(h => !ids.includes(h.id))); toast(msg, () => save(old)) }
  return (
    <>
      <h1>Geçmiş</h1>
      <p className="lead">Kendi fotoğraf ve videolarınızla yaptığınız son 40 tespit. Yalnızca bu cihazda, küçük resim olarak durur.</p>
      {list.length === 0 ? <div className="card"><p className="muted">Henüz kayıt yok. Bir fotoğraf çektiğinizde sonuç buraya eklenir.</p><Link className="btn" to="/tespit">Fotoğrafta say</Link></div> : <>
        <div className="row" style={{ marginBottom: '1rem' }}><button className="btn ghost" onClick={() => remove(list.map(h => h.id), 'Geçmiş temizlendi')}>Tümünü temizle</button></div>
        <div className="hist">{list.map(h => <figure className="card" key={h.id}>
          {h.thumb ? <img src={h.thumb} alt="" loading="lazy" /> : <div className="noimg" />}
          <figcaption><b>{h.halys} kahverengi kokarca</b>
            <span className="note">{h.kind === 'ağaç' ? 'Ağaç tarama' : 'Fotoğraf'} · {new Date(h.when).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short' })}</span>
            <span className="note">{h.green} yeşil kokarca, {h.other} diğer böcek{h.eggs ? `, ${h.eggs} küme` : ''}</span></figcaption>
          <button className="btn ghost sm" onClick={() => remove([h.id], 'Kayıt silindi')}>Sil</button></figure>)}</div></>}
    </>
  )
}
