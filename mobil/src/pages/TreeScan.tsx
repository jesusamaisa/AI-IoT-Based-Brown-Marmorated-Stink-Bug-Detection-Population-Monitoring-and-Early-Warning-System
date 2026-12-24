import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, CLASS_COLORS, type OrchardRow, type TreeInfo, type TreeScanResponse, type TreeTrack } from '../api'
import QualityNote from '../components/QualityNote'
import ShareButton from '../components/ShareButton'
import { toast } from '../components/Toast'
import { ask } from '../lib/expert'
import { buzz, keepAwake } from '../lib/device'
import { addHistory, fileKey } from '../lib/history'
import { checkFiles, tooSmall } from '../lib/quality'
import { lastLive } from '../lib/live'
import { unsureConf } from '../lib/track'
import { getMode } from '../platform'

const KOK = ['halyomorpha_halys', 'palomena_prasina', 'nezara_viridula']

export default function TreeScan() {
  const [info, setInfo] = useState<TreeInfo | null>(null)
  const [res, setRes] = useState<TreeScanResponse | null>(() => new URLSearchParams(window.location.search || window.location.hash.split('?')[1]).has('canli') ? lastLive.result : null)
  const [busy, setBusy] = useState(false)
  const [prog, setProg] = useState(0)
  const [err, setErr] = useState('')
  const [warn, setWarn] = useState<string[]>([])
  const [conf, setConf] = useState(0.45)
  const [files, setFiles] = useState<File[]>([])
  const [removed, setRemoved] = useState<Set<number>>(new Set())
  const [orchards, setOrchards] = useState<OrchardRow[]>([])
  const [params] = useSearchParams()
  const [oid, setOid] = useState(Number(params.get('bahce')) || 0)
  const [row, setRow] = useState(Number(params.get('sira')) || 1)
  const [col, setCol] = useState(Number(params.get('agac')) || 1)
  const [saved, setSaved] = useState('')
  const filmRef = useRef<HTMLInputElement>(null)
  const videoRef = useRef<HTMLInputElement>(null)
  const photoRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.treeInfo().then(i => { setInfo(i); setConf(i.default_conf) }).catch(() => {})
    api.orchards().then(o => { setOrchards(o); setOid(x => x || o[0]?.id || 0) }).catch(() => {})
  }, [])

  async function run(fs: File[]) {
    if (!fs.length) return
    setFiles(fs); setBusy(true); setProg(0); setErr(''); setSaved(''); setRes(null); setRemoved(new Set())
    if (fs !== files) { setWarn([]); checkFiles(fs).then(setWarn).catch(() => {}) }
    keepAwake(true)
    try {
      const r = await api.treeScan(fs, conf, setProg), n = (...c: string[]) => r.tracks.filter(t => c.includes(t.cls)).length
      setRes(r); buzz()
      void addHistory({ kind: 'ağaç', halys: n('halyomorpha_halys'), green: n('palomena_prasina', 'nezara_viridula'), other: n('diger_bocek'), eggs: n('yumurta_kumesi'), src: fileKey(fs) }, r.best_frame)
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false); keepAwake(false) }
  }

  const [asked, setAsked] = useState<Set<number>>(new Set())
  useEffect(() => setAsked(new Set()), [res])
  async function askExpert(k: TreeTrack) {
    try { const sent = await ask(k.crop!, k.cls, k.conf); setAsked(new Set(asked).add(k.id)); toast(sent ? 'Soru uzmana gönderildi' : 'Soru kaydedildi, sunucuya bağlanınca gönderilecek') } catch (e) { toast((e as Error).message) }
  }
  const tracks = (res?.tracks ?? []).filter(t => !removed.has(t.id))
  const count = (...c: string[]) => tracks.filter(t => c.includes(t.cls)).length
  const halys = count('halyomorpha_halys'), green = count('palomena_prasina', 'nezara_viridula'), other = count('diger_bocek'), eggs = count('yumurta_kumesi')
  const orchard = orchards.find(o => o.id === oid)

  async function save() {
    if (!orchard || !res) return
    setErr('')
    try {
      await api.addScan(orchard.id, { row: row - 1, col: col - 1, halys, green, other, eggs, source: res.kind === 'video' ? 'video' : 'fotoğraf', note: '' })
      setSaved(`${orchard.name}: sıra ${row}, ağaç ${col} kaydedildi.`)
    } catch (e) { setErr((e as Error).message) }
  }

  return (
    <>
      <h1>Ağaç tara</h1>
      <p className="lead">Fındık dallarını yavaşça gezerek 10–60 saniyelik bir video çekin. Sistem böcekleri bulur, kamera hareketini
        izleyerek aynı böceği bir kez sayar ve ağaç başına sayı verir.</p>

      <div className="split">
        <div className="grid">
          <div className="card">
            <div className="row">
              <Link className="btn" to={`/canli?${params}`}>📹 Canlı tara</Link>
              <button className="btn ghost" disabled={busy} onClick={() => filmRef.current?.click()}>🎥 Video çek</button>
              <button className="btn ghost" disabled={busy} onClick={() => videoRef.current?.click()}>Video seç</button>
              <input ref={filmRef} type="file" accept="video/*" capture="environment" hidden onChange={e => { run([...(e.target.files ?? [])]); e.target.value = '' }} />
              <button className="btn ghost" disabled={busy} onClick={() => photoRef.current?.click()}>Fotoğraf seç (en çok 20)</button>
              <input ref={videoRef} type="file" accept="video/*" hidden onChange={e => { run([...(e.target.files ?? [])]); e.target.value = '' }} />
              <input ref={photoRef} type="file" accept="image/*" multiple hidden onChange={e => { run([...(e.target.files ?? [])]); e.target.value = '' }} />
            </div>
            <div className="row" style={{ marginTop: '.8rem', justifyContent: 'space-between' }}>
              <label className="chk">Güven eşiği
                <input type="range" min={0.1} max={0.8} step={0.05} value={conf} onChange={e => setConf(+e.target.value)} />
                <b>{conf.toFixed(2)}</b></label>
              <button className="btn ghost" disabled={!files.length || busy} onClick={() => run(files)}>Yeniden tara</button>
            </div>
            <p className="note">Videoda her böcek bir kez sayılır. Fotoğraflar arasında takip yapılamaz: aynı böceği iki fotoğrafta çekerseniz iki kez sayılır.</p>
          </div>

          {(busy || err || res) && <div className="card">
            <QualityNote items={[...warn, res && tooSmall(res.tracks.map(t => t.size))]} />
            {busy && <><p><span className="spinner" /> Taranıyor{prog > 0 ? ` · %${Math.round(prog * 100)}` : '…'}</p>
              {prog > 0 && <progress value={prog} max={1} style={{ width: '100%' }} />}
              <p className="note">{getMode() === 'offline' ? 'Telefonda taranıyor. Videonun ilk 60 saniyesi incelenir; birkaç dakika sürebilir, ekranı açık tutun.' : 'Sunucuda taranıyor; bir dakikalık video birkaç dakika sürebilir.'}</p></>}
            {err && <div className="alert yüksek">Hata: {err}</div>}
            {res && <>
              <h3>En çok kokarcanın göründüğü kare</h3>
              {res.best_frame && <img className="result-img" src={res.best_frame} alt="en yoğun kare" />}
              <div className="note" style={{ marginTop: '.4rem' }}>
                {res.kind === 'video' ? `${res.seconds} saniye · ${res.frames} kare incelendi` : `${res.frames} fotoğraf incelendi`}
                {res.kind === 'video' && res.naive_sum > 0 && ` · takip olmasaydı ${res.naive_sum} sayılacaktı`}
              </div>
            </>}
          </div>}

          {res && tracks.length > 0 && <div className="card">
            <h3>Bulunan böcekler ({tracks.length})</h3>
            <p className="note">Yanlış bulunanı “sayma” ile çıkarın; sayı ve kayıt buna göre güncellenir.</p>
            <div className="crops">
              {tracks.map(t => (
                <figure key={t.id}>
                  {t.crop && <img src={t.crop} alt={t.label_tr} />}
                  <figcaption><i style={{ background: CLASS_COLORS[t.cls] }} />{t.unsure ?? unsureConf(t.conf, t.cls) ? `Türü belirsiz (en çok benzeyen: ${t.label_tr})` : t.label_tr} · {(t.conf * 100).toFixed(0)}%</figcaption>
                  <button className="btn ghost" onClick={() => { setRemoved(new Set(removed).add(t.id)); setSaved('') }}>Sayma</button>
                  {t.crop && !asked.has(t.id) && <button className="btn ghost" onClick={() => void askExpert(t)}>Uzmana sor</button>}
                </figure>))}
            </div>
          </div>}
        </div>

        <div className="grid">
          {res && <>
            <div className="grid g2">
              <div className="card stat"><span className="v" style={{ color: 'var(--halys)' }}>{halys}</span><span className="l">Kahverengi kokarca</span></div>
              <div className="card stat"><span className="v">{green}</span><span className="l">Yeşil kokarcalar</span></div>
              <div className="card stat"><span className="v">{other}</span><span className="l">Diğer böcek</span></div>
              <div className="card stat"><span className="v">{eggs}</span><span className="l">Yumurta / yavru kümesi</span></div>
            </div>
            {eggs > 0 && <div className="alert orta"><b>Yumurta ya da yavru kümesi bulundu.</b> Kümedeki yavrular tek tek sayılmaz.
              Yaprağı koparıp yok etmeden önce türünü bir uzmana doğrulatın: faydalı böceklerin yumurtaları da benzeyebilir.</div>}
            {res.best_frame && <ShareButton image={res.best_frame} title={`Ağaç taraması: ${halys} kahverengi kokarca`}
              line={`${green} yeşil kokarca, ${other} diğer böcek, ${eggs} yumurta ya da yavru kümesi.${oid && saved ? ` ${orchard?.name}, sıra ${row}, ağaç ${col}.` : ''}`} />}
            <div className="card">
              <h3>Bahçe haritasına kaydet</h3>
              {orchards.length === 0 ? <p className="muted">Önce <Link to="/bahce">bahçe haritasında</Link> bahçenizi ekleyin.</p> : <div className="grid">
                <select value={oid} onChange={e => { setOid(+e.target.value); setSaved('') }}>
                  {orchards.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}</select>
                <div className="row">
                  <label className="chk">Sıra <input type="number" min={1} max={orchard?.rows} value={row} onChange={e => setRow(+e.target.value)} style={{ width: '4.5rem' }} /></label>
                  <label className="chk">Ağaç <input type="number" min={1} max={orchard?.cols} value={col} onChange={e => setCol(+e.target.value)} style={{ width: '4.5rem' }} /></label>
                </div>
                <button className="btn" disabled={!!saved} onClick={save}>Kaydet</button>
                {saved && <div className="alert düşük">{saved} <Link to={`/bahce?id=${oid}`}>Haritayı aç</Link></div>}
              </div>}
            </div>
          </>}
          <div className="card">
            <h3>Nasıl çekilmeli?</h3>
            <ul className="muted" style={{ paddingLeft: '1.2rem', margin: 0 }}>
              <li>Dala 30–60 cm yaklaşın; böcek ekranda en az tırnak kadar görünsün.</li>
              <li>Telefonu yavaş ve sarsmadan gezdirin; ani dönüş sayımı bozar.</li>
              <li>Yaprak altlarını ve çotanakları da gösterin.</li>
              <li>Gölgede ya da bulutlu havada parlamasız çekin.</li>
            </ul>
          </div>
          <div className="card note">
            {info?.model ? <>Model: <b>{info.model}</b>. </> : 'Ağaç modeli henüz yüklü değil. '}
            Model internetteki yakın çekim doğa fotoğraflarıyla eğitildi; gerçek fındık bahçesi videosunda henüz ölçülmedi.
            Bulunan sayı ağaçtaki gerçek sayının altında olabilir: yaprak arkasındaki böcek görünmez. İlaçlama kararını yalnızca bu sayıya dayandırmayın.
            {res && !KOK.some(k => count(k)) && ' “0 kokarca” bahçede kokarca olmadığı anlamına gelmez.'}
          </div>
        </div>
      </div>
    </>
  )
}
