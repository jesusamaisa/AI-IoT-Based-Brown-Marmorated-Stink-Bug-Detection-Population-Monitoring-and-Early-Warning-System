import { useState } from 'react'
import { getFastModel, getForceOffline, getMode, getServer, isNative, probe, setFastModel, setForceOffline, setServer } from '../platform'
import Account from '../components/Account'
import { getSync, lastSync, setSync, syncNow } from '../offline/sync'
import { getNotify, getWeekly, getReport, setNotify, setReport, setWeekly, syncRunner } from '../notify'
import CommonSettings from '../components/CommonSettings'
import { showIntro } from '../components/Intro'
import ModeBadge from '../components/ModeBadge'
import { getBuzz, setBuzz } from '../lib/prefs'

export default function Settings() {
  const [url, setUrl] = useState(getServer())
  const [force, setForce] = useState(getForceOffline())
  const [fast, setFast] = useState(getFastModel())
  const [msg, setMsg] = useState('')
  const [note, setNote] = useState(getNotify())
  const [week, setWeek] = useState(getWeekly())
  const [rep, setRep] = useState(getReport()), [sync, setSy] = useState(getSync()), [syncMsg, setSyncMsg] = useState('')
  const [noteMsg, setNoteMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [vib, setVib] = useState(getBuzz())

  async function save() {
    setBusy(true); setMsg('')
    setServer(url); setForceOffline(force)
    const m = await probe()
    setBusy(false)
    void syncRunner()
    setMsg(m === 'server' ? 'Sunucuya bağlanıldı. Tüm özellikler (SAHI, ısı haritası, tür sınıflandırıcı, Claude asistanı) açık.'
      : force ? 'Çevrimdışı mod seçildi.' : url ? 'Sunucuya ulaşılamadı; çevrimdışı modda çalışılıyor. Adresi ve aynı Wi-Fi ağında olduğunuzu kontrol edin.'
        : 'Sunucu adresi boş; çevrimdışı modda çalışılıyor.')
  }

  async function toggle(set: (v: boolean) => Promise<boolean>, show: (v: boolean) => void, v: boolean) {
    show(v); setNoteMsg('')
    const ok = await set(v).catch(() => false)
    if (!ok) { show(false); setNoteMsg('Bildirim izni verilmedi. Telefonun Ayarlar > Uygulamalar > Kokarca Dedektörü > Bildirimler bölümünden açabilirsiniz.') }
  }

  return (
    <>
      <h1>Ayarlar</h1>
      <p className="lead">Uygulama iki modda çalışır. <b>Sunucu modunda</b> bilgisayarınızdaki (ya da bir sunucudaki) Kokarca Dedektörü
        arka ucuna bağlanır ve web sürümündeki her şey çalışır. <b>Çevrimdışı modda</b> tespit telefonun içinde YOLO11 modeliyle
        yapılır; tuzak, risk ve bölge verileri uygulamanın içindeki anlık görüntüden gelir.</p>
      <div className="split">
        <div className="card grid">
          <div className="row" style={{ justifyContent: 'space-between' }}><h2 style={{ margin: 0 }}>Bağlantı</h2><ModeBadge /></div>
          <label>Sunucu adresi
            <input type="url" inputMode="url" placeholder="http://192.168.1.20:8000" value={url}
              onChange={e => setUrl(e.target.value)} style={{ width: '100%' }} /></label>
          <label className="chk"><input type="checkbox" checked={force} onChange={e => setForce(e.target.checked)} />
            Her zaman çevrimdışı çalış</label>
          <button className="btn" disabled={busy} onClick={save}>{busy ? 'Deneniyor…' : 'Kaydet ve bağlan'}</button>
          {msg && <div className={`alert ${getMode() === 'server' ? 'düşük' : 'orta'}`}>{msg}</div>}
        </div>
        <div className="card grid">
          <h2 style={{ margin: 0 }}>Cihazda tespit</h2>
          <label className="chk"><input type="checkbox" checked={fast} onChange={e => { setFast(e.target.checked); setFastModel(e.target.checked) }} />
            Hızlı model</label>
          <p className="note" style={{ margin: 0 }}>Hassas model testte kare başına ortalama 0,9 böcek yanıldı. Hızlı model yaklaşık 2–3 kat
            daha hızlıdır ama 1,9 böcek yanıldı. Sunucu modunda bu ayar kullanılmaz.</p>
        </div>
        <div className="card grid">
          <h2 style={{ margin: 0 }}>Bildirimler</h2>
          <label className="chk"><input type="checkbox" disabled={!isNative} checked={note} onChange={e => toggle(setNotify, setNote, e.target.checked)} />
            Risk yükselince bildir</label>
          <label className="chk"><input type="checkbox" disabled={!isNative} checked={week} onChange={e => toggle(setWeekly, setWeek, e.target.checked)} />
            Her pazar 09.00'da tarama hatırlat</label>
          <label className="chk"><input type="checkbox" disabled={!isNative} checked={rep} onChange={e => toggle(setReport, setRep, e.target.checked)} />
            Her pazar 19.00'da haftalık rapor</label>
          {noteMsg && <div className="alert orta">{noteMsg}</div>}
          <p className="note" style={{ margin: 0 }}>{isNative
            ? 'Uygulama kapalıyken yaklaşık 6 saatte bir sunucudaki uyarılara bakılır; sunucuya ulaşılamıyorsa yalnızca telefondaki ağaç taramaları izlenir. Pil tasarrufu açıksa Android kontrolü geciktirebilir.'
            : 'Bildirimler yalnızca Android uygulamasında çalışır.'}</p>
        </div>
        <Account onChange={() => { void syncRunner() }} />
        <div className="card grid">
          <h2 style={{ margin: 0 }}>Eşitleme</h2>
          <label className="chk"><input type="checkbox" checked={sync} onChange={e => { setSync(e.target.checked); setSy(e.target.checked) }} />Bahçe kayıtlarını sunucuyla kendiliğinden eşitle</label>
          <button className="btn ghost" style={{ justifySelf: 'start' }} disabled={getMode() !== 'server'} onClick={() => { setSyncMsg('Eşitleniyor…'); syncNow().then(n => setSyncMsg(n ? `Tamam: telefona ${n} yeni kayıt geldi.` : 'Tamam: iki taraf aynı.')).catch(e => setSyncMsg(`Olmadı: ${(e as Error).message}`)) }}>Şimdi eşitle</button>
          {syncMsg && <div className="alert orta" role="status">{syncMsg}</div>}
          <p className="note" style={{ margin: 0 }}>{lastSync() ? `Son eşitleme: ${new Date(lastSync()!).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short' })}. ` : ''}Bahçeler ve günlük iki yönde tamamlanır, silinenler de öbür tarafta silinir. Giriş yaptıysanız kendi hesabınızla, yapmadıysanız sunucudaki ortak bahçelerle eşitlenir.</p>
        </div>
        <CommonSettings beforeClear={async () => { await setNotify(false); await setWeekly(false); await setReport(false) }} />
        <div className="card grid">
          <h2 style={{ margin: 0 }}>Diğer</h2>
          <label className="chk"><input type="checkbox" checked={vib} onChange={e => { setBuzz(e.target.checked); setVib(e.target.checked) }} />Sayım bitince titreşim</label>
          <button className="btn ghost" style={{ justifySelf: 'start' }} onClick={showIntro}>Tanıtımı yeniden göster</button>
        </div>
        <div className="card">
          <h2>Bilgisayarı sunucu yapmak</h2>
          <ol style={{ paddingLeft: '1.2rem', margin: 0 }}>
            <li>Bilgisayarda proje klasöründe: <code>python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000</code></li>
            <li>Telefon ve bilgisayar aynı Wi-Fi ağında olsun; Windows güvenlik duvarı sorarsa özel ağlara izin verin.</li>
            <li>Bilgisayarın yerel IP adresini (<code>ipconfig</code> → IPv4) yukarıya <code>http://IP:8000</code> olarak yazın.</li>
          </ol>
          <p className="note">Claude API anahtarı yalnızca sunucudaki <code>.env</code> dosyasında durur; uygulamanın içinde hiçbir anahtar yoktur.</p>
        </div>
        <div className="card note">
          Kokarca Dedektörü {isNative ? 'Android uygulaması' : 'mobil web sürümü'} · sürüm 1.4.0<br />
          Çevrimdışı veriler, model eğitimi ve analizlerin uygulama derlendiği andaki hâlidir.
        </div>
      </div>
    </>
  )
}
