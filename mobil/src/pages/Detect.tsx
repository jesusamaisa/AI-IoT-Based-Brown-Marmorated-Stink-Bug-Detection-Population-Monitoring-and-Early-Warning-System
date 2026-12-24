import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera'
import { api, CLASS_COLORS, type DetectResponse } from '../api'
import QualityNote from '../components/QualityNote'
import ShareButton from '../components/ShareButton'
import { buzz } from '../lib/device'
import { addHistory, fileKey } from '../lib/history'
import { covered, trapCare, type Care } from '../lib/trapcare'
import { photoQuality, checkFiles } from '../lib/quality'
import { getMode, isNative, onMode, type Mode } from '../platform'

const TR: Record<string, string> = {
  halyomorpha_halys: 'Kahverengi kokarca', palomena_prasina: 'Yeşil kokarca',
  nezara_viridula: 'Güney yeşil kokarcası', diger_bocek: 'Diğer böcek',
}

export default function Detect() {
  const [samples, setSamples] = useState<{ id: string; kind: string; condition: string; url: string }[]>([])
  const [res, setRes] = useState<DetectResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [warn, setWarn] = useState<string[]>([])
  const [picked, setConf] = useState<number>() // kullanıcı seçmediyse modelin doğrulamada seçilen eşiği kullanılır
  const [defConf, setDefConf] = useState(0.2)
  const conf = picked ?? defConf
  const [sahi, setSahi] = useState(false)
  const [classify, setClassify] = useState(true)
  const [cam, setCam] = useState(false)
  const [showCam, setShowCam] = useState(false)
  const [over, setOver] = useState(false)
  const last = useRef<{ file?: File; sampleId?: string } | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  const nav = useNavigate()
  const [mode, setMode] = useState<Mode>(getMode())
  useEffect(() => onMode(setMode), [])
  const offline = mode === 'offline'

  /** Telefon kamerası ya da galeri (Capacitor Camera) -> File */
  async function shoot(source: CameraSource) {
    try {
      const p = await Camera.getPhoto({ source, resultType: CameraResultType.Uri, quality: 90, correctOrientation: true,
        promptLabelHeader: 'Fotoğraf', promptLabelCancel: 'Vazgeç', promptLabelPhoto: 'Galeriden seç', promptLabelPicture: 'Fotoğraf çek' })
      const blob = await fetch(p.webPath!).then(r => r.blob())
      run({ file: new File([blob], `foto.${p.format || 'jpg'}`, { type: blob.type || 'image/jpeg' }) })
    } catch (e) {
      const m = String((e as Error).message ?? e)
      if (!/cancel/i.test(m)) setErr(m.includes('denied') || m.includes('permission') ? 'Kamera / galeri izni verilmedi. Ayarlar > Uygulamalar > Kokarca Dedektörü > İzinler bölümünden açabilirsiniz.' : m)
    }
  }

  const [params] = useSearchParams()
  useEffect(() => { api.samples().then(setSamples).catch(() => {}) }, [])
  useEffect(() => { api.health().then(h => setDefConf(h.default_conf ?? 0.25)).catch(() => {}) }, [mode])
  useEffect(() => {
    const id = params.get('ornek')
    if (id) run({ sampleId: id })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const [care, setCare] = useState<Care | null>(null)
  async function run(src: { file?: File; sampleId?: string }) {
    if (last.current?.file !== src.file || !src.file) setWarn([])
    last.current = src
    setBusy(true); setErr('')
    try {
      const r = await api.detect({ ...src, conf: picked, sahi, classify, cam })
      setRes(r); setShowCam(false); buzz(); setCare(null)
      const pic = src.file ? Promise.resolve<Blob>(src.file) : fetch(samples.find(x => x.id === src.sampleId)?.url ?? r.image).then(x => x.blob())
      pic.then(photoQuality).then(q => setCare(trapCare(q, covered(r.detections, r.width, r.height)))).catch(() => {})
      if (src.file) {
        const c = r.summary.counts
        checkFiles([src.file]).then(setWarn).catch(() => {})
        void addHistory({ kind: 'tespit', halys: c.halyomorpha_halys ?? 0, green: (c.palomena_prasina ?? 0) + (c.nezara_viridula ?? 0), other: c.diger_bocek ?? 0, eggs: 0, src: fileKey([src.file]) }, r.image)
      }
    } catch (e) { setErr(String((e as Error).message)) } finally { setBusy(false) }
  }

  const kokarca = res ? res.detections.filter(d => d.cls !== 'diger_bocek') : []
  const s = res?.summary

  return (
    <>
      <h1>Kokarca tespiti</h1>
      <p className="lead">Tuzak, yaprak ya da elinizdeki böceğin fotoğrafını yükleyin. Model her böceği bulur, türünü
        tahmin eder ve kahverengi kokarca sayısına göre ne yapmanız gerektiğini söyler.</p>

      <div className="split">
        <div className="grid">
          <div className="card">
            {isNative && (
              <div className="capture" style={{ marginBottom: '.7rem' }}>
                <button className="btn" disabled={busy} onClick={() => shoot(CameraSource.Camera)}>📷 Fotoğraf çek</button>
                <button className="btn ghost" disabled={busy} onClick={() => shoot(CameraSource.Photos)}>🖼️ Galeriden seç</button>
              </div>)}
            {!isNative && <div className={`drop ${over ? 'over' : ''}`} onClick={() => fileRef.current?.click()}
              onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
              onDrop={e => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) run({ file: f }) }}>
              <b>Fotoğraf seçin</b> ya da buraya sürükleyin
              <div className="note">JPG/PNG · tuzak kamerası, telefon fotoğrafı</div>
            </div>}
            <input ref={fileRef} type="file" accept="image/*" hidden onChange={e => { const f = e.target.files?.[0]; if (f) run({ file: f }) }} />
            <div className="row" style={{ marginTop: '.8rem', justifyContent: 'space-between' }}>
              <label className="chk">Güven eşiği
                <input type="range" min={0.05} max={0.8} step={0.05} value={conf} onChange={e => setConf(+e.target.value)} />
                <b>{conf.toFixed(2)}</b></label>
              <label className="chk"><input type="checkbox" disabled={offline} checked={classify && !offline} onChange={e => setClassify(e.target.checked)} />Tür sınıflandırıcı</label>
              <label className="chk" title="Görüntüyü parçalara bölerek küçük böcekleri daha iyi bulur (daha yavaş)">
                <input type="checkbox" disabled={offline} checked={sahi && !offline} onChange={e => setSahi(e.target.checked)} />SAHI (küçük nesne)</label>
              <label className="chk" title="Modelin dikkat ettiği bölgeleri gösterir">
                <input type="checkbox" disabled={offline} checked={cam && !offline} onChange={e => setCam(e.target.checked)} />Isı haritası (EigenCAM)</label>
              <button className="btn ghost" disabled={!last.current || busy} onClick={() => last.current && run(last.current)}>Yeniden çalıştır</button>
            </div>
            {offline && <div className="offline-note" style={{ marginTop: '.6rem' }}>Çevrimdışı: tespit telefondaki modelle yapılıyor.
              Tür sınıflandırıcı, SAHI ve ısı haritası için Ayarlar'dan sunucuya bağlanın.</div>}
          </div>

          <div className="card">
            {busy && <p><span className="spinner" /> Analiz ediliyor…</p>}
            {err && <div className="alert yüksek">Hata: {err}</div>}
            {!res && !busy && <p className="muted">Sonuç burada görünecek. Aşağıdaki test görsellerinden birini deneyebilirsiniz.</p>}
            {res && (
              <>
                <QualityNote items={warn} />
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: '.5rem' }}>
                  <div className="legend">
                    {Object.entries(CLASS_COLORS).filter(([k]) => TR[k]).map(([k, c]) => <span key={k}><i style={{ background: c }} />{TR[k]}</span>)}
                  </div>
                  {res.cam && <button className="btn ghost" onClick={() => setShowCam(!showCam)}>{showCam ? 'Tespitleri göster' : 'Isı haritasını göster'}</button>}
                </div>
                <img className="result-img" src={showCam && res.cam ? res.cam : res.image} alt="tespit sonucu" />
                <div className="note" style={{ marginTop: '.4rem' }}>
                  {res.info.model} · {res.info.classifier ?? 'sınıflandırıcı yok'} · {res.info.sahi ? 'SAHI' : 'tam görüntü'} ·
                  tespit {res.info.det_ms} ms · toplam {res.info.total_ms} ms · {res.width}×{res.height}
                </div>
              </>
            )}
          </div>

          <div className="card">
            <h3>Test görselleri (modelin eğitimde görmediği)</h3>
            <div className="thumbs">
              {samples.map(s => (
                <button key={s.id} onClick={() => run({ sampleId: s.id })} title={s.id}>
                  <img src={s.url} alt={s.id} loading="lazy" />
                  <span>{s.kind === 'trap' ? (s.condition === 'day' ? 'tuzak · gündüz' : 'tuzak · gece') : s.kind === 'closeup' ? 'yakın çekim' : 'internet'}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="grid">
          {s && (
            <>
              <div className="grid g2">
                <div className="card stat"><span className="v" style={{ color: 'var(--halys)' }}>{s.counts.halyomorpha_halys ?? 0}</span><span className="l">Kahverengi kokarca</span></div>
                <div className="card stat"><span className="v">{(s.counts.palomena_prasina ?? 0) + (s.counts.nezara_viridula ?? 0)}</span><span className="l">Yeşil kokarca türleri</span></div>
                <div className="card stat"><span className="v">{s.counts.diger_bocek ?? 0}</span><span className="l">Diğer böcek</span></div>
                <div className="card stat"><span className="v"><span className={`badge b-${s.alert_level}`}>{s.alert_level}</span></span><span className="l">Uyarı düzeyi</span></div>
              </div>
              <div className={`alert ${s.alert_level}`}><b>Öneri:</b> {s.advice}</div>
              {care && <div className={`alert ${care.level}`}><b>🪤 {care.title}.</b> {care.text} <span className="note">Yalnızca tuzak fotoğrafı için geçerlidir; sınırlar örnektir.</span></div>}
              <button className="btn" onClick={() => nav('/asistan', { state: { context: `Tuzakta ${s.counts.halyomorpha_halys ?? 0} kahverengi kokarca, ${(s.counts.palomena_prasina ?? 0)} yeşil kokarca, ${s.counts.diger_bocek ?? 0} diğer böcek tespit edildi (uyarı: ${s.alert_level}).` } })}>
                Bu sonuçla asistana sor →
              </button>
              {res && <ShareButton image={res.image} title={`${s.counts.halyomorpha_halys ?? 0} kahverengi kokarca bulundu`}
                line={`${(s.counts.palomena_prasina ?? 0) + (s.counts.nezara_viridula ?? 0)} yeşil kokarca, ${s.counts.diger_bocek ?? 0} diğer böcek. Uyarı düzeyi: ${s.alert_level}.`} />}
              <div className="card">
                <h3>Kokarcalar ({kokarca.length})</h3>
                <div style={{ maxHeight: 360, overflowY: 'auto' }}>
                  <table className="t">
                    <thead><tr><th>Sonuç</th><th>Tespit</th><th>Tür modeli</th></tr></thead>
                    <tbody>
                      {kokarca.slice(0, 200).map((d, i) => (
                        <tr key={i}>
                          <td><i style={{ display: 'inline-block', width: 9, height: 9, background: CLASS_COLORS[d.cls], borderRadius: 2, marginRight: 6 }} />{TR[d.cls]}</td>
                          <td>{(d.det_conf * 100).toFixed(0)}%</td>
                          <td title={d.species_top3.map(([n, p]) => `${TR[n] ?? n}: ${(p * 100).toFixed(0)}%`).join('\n')}>
                            {d.species ? `${TR[d.species] ?? d.species} ${((d.species_conf ?? 0) * 100).toFixed(0)}%` : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="note">Tespit modeli kutuyu bulur; tür modeli (iNaturalist fotoğraflarıyla eğitildi) kırpıntıyı ikinci kez sınıflandırır.
                  Tür modeli %60'tan eminse son kararı o verir.</p>
              </div>
            </>
          )}
          {!s && <div className="card"><h3>Nasıl çalışır?</h3>
            <ol className="muted" style={{ paddingLeft: '1.2rem', margin: 0 }}>
              <li>YOLO modeli görüntüdeki tüm böcekleri kutular.</li>
              <li>Yeterince büyük her böcek tür sınıflandırıcısına gönderilir.</li>
              <li>Kahverengi kokarca sayısı uyarı eşikleriyle karşılaştırılır.</li>
              <li>İsterseniz SAHI ile küçük böcekler, EigenCAM ile modelin baktığı yerler gösterilir.</li>
            </ol></div>}
        </div>
      </div>
    </>
  )
}
