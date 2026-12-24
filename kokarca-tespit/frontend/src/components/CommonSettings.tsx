import { useRef, useState } from 'react'
import { api, type Backup } from '../api'
import { isApp, saveFile } from '../lib/device'
import { fileName } from '../lib/exporter'
import { clearDevice, getBig, getTheme, setBig, setTheme, type Theme } from '../lib/prefs'
import { CROPS, getCrop, setCrop } from '../lib/crops'
import { getLang, setLang } from '../lib/i18n'
import { toast } from './Toast'

const LAST = 'kokarca.sonYedek'
/** Web ve telefonda ortak ayarlar: görünüm, yedek, gizlilik */
export default function CommonSettings({ beforeClear }: { beforeClear?: () => Promise<unknown> }) {
  const [theme, setT] = useState(getTheme()), [big, setB] = useState(getBig())
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [last, setLast] = useState(localStorage.getItem(LAST))
  const pick = useRef<HTMLInputElement>(null)

  async function backup() {
    setMsg(null)
    try {
      const b = await api.backup()
      if (!b.orchards.length) { setMsg({ ok: false, text: 'Yedeklenecek bahçe yok.' }); return }
      if (await saveFile(fileName('kokarca_yedek', 'json'), new Blob([JSON.stringify(b, null, 1)], { type: 'application/json' }))) {
        const now = new Date().toISOString(); localStorage.setItem(LAST, now); setLast(now)
        setMsg({ ok: true, text: `${b.orchards.length} bahçe yedeklendi. Dosyayı başka bir yere de kopyalayın.` })
      }
    } catch (e) { setMsg({ ok: false, text: (e as Error).message }) }
  }
  async function restore(f: File) {
    setMsg(null)
    try {
      let b: Backup
      try { b = JSON.parse(await f.text()) as Backup } catch { throw new Error('Bu dosya okunamadı. Kokarca Dedektörü yedeği seçin.') }
      if (b?.app !== 'kokarca' || b.version !== 1 || !Array.isArray(b.orchards)) throw new Error('Bu dosya bir Kokarca Dedektörü yedeği değil.')
      const n = await api.restore(b)
      setMsg({ ok: true, text: n.orchards + n.scans + n.events ? `Eklendi: ${n.orchards} bahçe, ${n.scans} tarama, ${n.events} günlük kaydı.` : 'Yedekteki bütün kayıtlar zaten vardı, bir şey değişmedi.' })
    } catch (e) { setMsg({ ok: false, text: (e as Error).message }) }
  }
  async function clear() {
    if (!window.confirm(isApp ? 'Bu telefondaki bütün bahçeler, günlük, geçmiş ve ayarlar silinsin mi? Bu işlem geri alınamaz. Yedek almadıysanız önce yedek alın.'
      : 'Bu tarayıcıdaki geçmiş ve ayarlar silinsin mi? Sunucudaki bahçeler silinmez.')) return
    try { await beforeClear?.(); clearDevice(); window.location.href = '/' } catch (e) { toast(`Silinemedi: ${(e as Error).message}`) }
  }

  const [crop, setC] = useState(getCrop().id)
  return <>
    <div className="card grid">
      <h2 style={{ margin: 0 }}>Görünüm</h2>
      <div className="row"><span className="muted">Tema</span><div className="chips">{(['sistem', 'açık', 'koyu'] as Theme[]).map(t =>
        <button key={t} className={theme === t ? 'on' : ''} aria-pressed={theme === t} onClick={() => { setTheme(t); setT(t) }}>{t === 'sistem' ? 'Cihazla aynı' : t === 'açık' ? 'Açık' : 'Koyu'}</button>)}</div></div>
      <label className="chk"><input type="checkbox" checked={big} onChange={e => { setBig(e.target.checked); setB(e.target.checked) }} />Büyük yazı</label>
      <div className="row"><span className="muted">Dil / Language</span><div className="chips">{(['tr', 'en'] as const).map(l => <button key={l} className={getLang() === l ? 'on' : ''} aria-pressed={getLang() === l} onClick={() => setLang(l)}>{l === 'tr' ? 'Türkçe' : 'English'}</button>)}</div></div>
      <p className="note" style={{ margin: 0 }}>İngilizce; menü, Bugün, canlı tarama, kameralar ve haftalık raporda vardır. Other pages stay in Turkish.</p>
      <label>Yetiştirdiğiniz ürün <select value={crop} onChange={e => { setCrop(e.target.value); setC(e.target.value) }}>{CROPS.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <p className="note" style={{ margin: 0 }}>Bugün sayfasındaki öneri ürüne göre değişir. Model böceği arar, bitkiyi tanımaz; fındık dışındaki ürünlerde ölçülmedi.</p>
    </div>
    <div className="card grid">
      <h2 style={{ margin: 0 }}>Yedekleme</h2>
      <p style={{ margin: 0 }}>{isApp ? 'Bahçeler ve günlük yalnızca bu telefonda durur. Uygulama silinirse kaybolur; ara sıra yedek alın.' : 'Bahçeler bu sunucuda durur. Yedek dosyası telefon uygulamasında da açılır.'}</p>
      <div className="row"><button className="btn" onClick={backup}>Yedek al</button>
        <button className="btn ghost" onClick={() => pick.current?.click()}>Yedekten yükle</button>
        <input ref={pick} type="file" accept=".json,application/json" hidden onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void restore(f) }} /></div>
      {msg && <div className={`alert ${msg.ok ? 'düşük' : 'orta'}`} role="status">{msg.text}</div>}
      <p className="note" style={{ margin: 0 }}>{last ? `Son yedek: ${new Date(last).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short' })}. ` : 'Henüz yedek alınmadı. '}
        Yükleme var olan kayıtları silmez, eksikleri ekler. Fotoğraflar ve geçmiş yedeğe girmez.</p>
    </div>
    <div className="card">
      <h2>Gizlilik ve veriler</h2>
      <ul className="tips">
        <li>Fotoğraf ve videolar tespit için işlenir, sunucuda saklanmaz.{isApp && ' Çevrimdışı modda telefondan hiç çıkmaz.'}</li>
        <li>"Geçmiş" yalnızca küçük resim ve sayı tutar; bu cihazdadır.</li>
        <li>Paylaştığınız görselde fotoğrafın konum bilgisi bulunmaz.</li>
        <li>"Kokarca bildir" ile yazdığınız konum {isApp ? 'sunucuya bağlıysanız sunucuya, değilseniz telefona kaydedilir.' : 'bu sunucuya kaydedilir.'}</li>
        <li>Uygulamada reklam ve kullanım takibi yoktur.</li>
      </ul>
      <button className="btn ghost danger" style={{ marginTop: '.8rem' }} onClick={clear}>{isApp ? 'Telefondaki tüm verileri sil' : 'Bu tarayıcıdaki verileri sil'}</button>
    </div>
  </>
}
