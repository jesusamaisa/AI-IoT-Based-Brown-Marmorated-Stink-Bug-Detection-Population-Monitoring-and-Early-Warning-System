import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { enter, getUser, leave, refreshUser, type User } from '../lib/account'
import { isApp } from '../lib/device'
import { online } from '../lib/net'

/** İsteğe bağlı hesap: giriş yapan kişi sunucuda yalnızca kendi bahçelerini görür. */
export default function Account({ onChange }: { onChange?: () => void }) {
  const [me, setMe] = useState<User | null>(getUser()), [name, setName] = useState(''), [pw, setPw] = useState('')
  const [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  useEffect(() => { if (getUser() && online()) refreshUser().then(setMe).catch(() => setMe(getUser())) }, [])
  async function go(kind: 'giris' | 'kayit') {
    setBusy(true); setErr('')
    try { setMe(await enter(kind, name, pw)); setPw(''); onChange?.() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  return <div className="card grid"><h2 style={{ margin: 0 }}>Hesap (isteğe bağlı)</h2>
    {me ? <><p style={{ margin: 0 }}><b>{me.name}</b> olarak giriş yapıldı{me.role === 'uzman' && ' · uzman'}.{me.role === 'uzman' && <> <Link to="/uzman">Bekleyen soruları aç</Link></>}</p>
      <button className="btn ghost" style={{ justifySelf: 'start' }} onClick={() => void leave().then(() => { setMe(null); onChange?.() })}>Çıkış yap</button></>
      : !online() ? <p className="muted" style={{ margin: 0 }}>Hesap için önce sunucuya bağlanın. Hesap olmadan da her şey bu telefonda çalışır.</p>
        : <form className="grid" onSubmit={e => { e.preventDefault(); void go('giris') }}>
          <label>Kullanıcı adı <input type="text" autoComplete="username" autoCapitalize="none" value={name} onChange={e => setName(e.target.value)} style={{ width: '100%' }} /></label>
          <label>Parola (en az 8 karakter) <input type="password" autoComplete="current-password" value={pw} onChange={e => setPw(e.target.value)} style={{ width: '100%' }} /></label>
          <div className="row"><button className="btn" disabled={busy || name.trim().length < 3 || pw.length < 8}>Giriş yap</button>
            <button type="button" className="btn ghost" disabled={busy || name.trim().length < 3 || pw.length < 8} onClick={() => void go('kayit')}>Yeni hesap aç</button></div></form>}
    {err && <div className="alert orta" role="alert">{err}</div>}
    <p className="note" style={{ margin: 0 }}>{isApp ? 'Hesap, bağlandığınız sunucudadır.' : 'Giriş yapmadan eklenen bahçeler ortaktır; giriş yapınca yalnızca sizinkiler görünür. Ortak bahçeyi hesabınıza almak için girişten önce yedek alın, sonra yükleyin.'}
      {' '}Sunucu adresi https ile başlamıyorsa parola yerel ağda şifresiz gider; başka yerde kullandığınız bir parolayı yazmayın.</p>
  </div>
}
