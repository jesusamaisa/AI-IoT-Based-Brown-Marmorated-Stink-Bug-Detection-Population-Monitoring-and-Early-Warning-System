import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, CLASS_COLORS } from '../api'
import { buzz, keepAwake, shareFile } from '../lib/device'
import { addHistory } from '../lib/history'
import { t } from '../lib/i18n'
import { lastLive, LIVE, LiveScan as Engine, type LiveMode, type LiveState, type Shot } from '../lib/live'
import { getVoice, hush, say, setVoice } from '../lib/speech'
import { Counter, TR, unsure } from '../lib/track'
import { toast } from '../components/Toast'

const ECO = 'kokarca.canliTasarruf'
type Caps = { zoom?: { min: number; max: number; step: number }; torch?: boolean }
const HINT = {
  uzak: t('Biraz yaklaşın: böcekler küçük görünüyor', 'Move closer: the insects look small'), 'karanlık': t('Görüntü karanlık', 'Too dark'),
  'bulanık': t('Görüntü bulanık, telefonu sabit tutun', 'Blurry, hold the phone steady'), 'hızlı': t('Yavaş gezdirin', 'Move slowly'), '': '',
}
function cameraError(e: unknown) {
  const n = (e as DOMException)?.name
  if (n === 'NotAllowedError') return t('Kamera izni verilmedi. İzin verip yeniden başlatın.', 'Camera permission was denied. Allow it and start again.')
  if (n === 'NotFoundError' || n === 'OverconstrainedError') return t('Bu cihazda kamera bulunamadı.', 'No camera was found on this device.')
  if (n === 'NotReadableError') return t('Kamerayı başka bir uygulama kullanıyor.', 'Another app is using the camera.')
  return t('Kamera açılamadı: ', 'Could not open the camera: ') + (e as Error).message
}

export default function LiveScan() {
  const nav = useNavigate(), [params] = useSearchParams()
  const video = useRef<HTMLVideoElement>(null), over = useRef<HTMLCanvasElement>(null), inset = useRef<HTMLCanvasElement>(null)
  const eng = useRef<Engine | null>(null), stream = useRef<MediaStream | null>(null), speak = useRef<ReturnType<typeof setTimeout>>(undefined), run = useRef(0)
  const [on, setOn] = useState<'kapalı' | 'açılıyor' | 'açık'>('kapalı')
  const [st, setSt] = useState<LiveState | null>(null)
  const [last, setLast] = useState<{ id: number; cls: string; sure: boolean } | null>(null)
  const [shots, setShots] = useState<Shot[]>([])
  const [err, setErr] = useState('')
  const [voice, setV] = useState(getVoice())
  const [mode, setMode] = useState<LiveMode>(localStorage.getItem(ECO) === '1' ? 'tasarruf' : 'hassas')
  const [caps, setCaps] = useState<Caps>({}), [zoom, setZoom] = useState(1), [torch, setTorch] = useState(false)
  const voiceOn = useRef(voice)

  function close() {
    run.current++; eng.current?.stop(); eng.current = null
    stream.current?.getTracks().forEach(x => x.stop()); stream.current = null
    clearTimeout(speak.current); keepAwake(false)
  }
  useEffect(() => { void api.liveReady(LIVE[mode].size) }, [mode]) // model kamera açılmadan yüklensin
  useEffect(() => {
    const hide = () => { // arka planda kamera açık kalmasın; sayım silinmez, ekrana dönünce sürer
      const v = document.hidden
      if (eng.current) eng.current.paused = v
      stream.current?.getVideoTracks().forEach(x => { x.enabled = !v })
    }
    document.addEventListener('visibilitychange', hide)
    return () => { document.removeEventListener('visibilitychange', hide); close(); hush() }
  }, [])

  async function start() {
    close(); setErr(''); setOn('açılıyor'); setSt(null); setLast(null); setShots([]); setTorch(false)
    const id = run.current
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error(t('Tarayıcı kameraya yalnızca https ya da localhost adresinde izin verir.', 'The browser only allows the camera on https or localhost.'))
      const s = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } } })
      if (id !== run.current) { s.getTracks().forEach(x => x.stop()); return }
      stream.current = s
      const v = video.current!, tr = s.getVideoTracks()[0]
      v.srcObject = s; await v.play()
      const c = (tr.getCapabilities?.() ?? {}) as Caps
      setCaps(c); setZoom(c.zoom?.min ?? 1); keepAwake(true); setOn('açık')
      tr.addEventListener('ended', () => { if (id === run.current) setErr(t('Kamera kapandı. Yeniden başlatın.', 'The camera stopped. Start again.')) })
      eng.current = new Engine(v, over.current!, inset.current!, mode, api.live, {
        state: setSt,
        found: (n, k) => {
          buzz(); setLast({ id: k.id, cls: Counter.cls(k), sure: !unsure(k) })
          clearTimeout(speak.current) // art arda bulunanlar tek cümlede söylensin
          if (voiceOn.current) speak.current = setTimeout(() => { void say(t(`${n} kokarca`, `${n} stink bugs`)) }, 700)
        },
        shot: x => setShots(p => [...p, x]),
        slow: m => { setMode(m); toast(m === 'tasarruf' ? t('Cihaz yavaş kaldı: en küçük modele geçildi, daha yakından çekin', 'Slow device: switched to the smallest model, move closer') : t('Cihaz yavaş kaldı: daha küçük modele geçildi', 'Slow device: switched to a smaller model')) },
        error: m => setErr(t('Tespit çalışmadı: ', 'Detection failed: ') + m),
      })
    } catch (e) { if (id === run.current) { close(); setOn('kapalı'); setErr(cameraError(e)) } }
  }

  function done() {
    const r = eng.current?.result()
    close(); setOn('kapalı')
    if (!r) return
    if (!r.best_frame && shots.length) r.best_frame = shots[shots.length - 1].url
    lastLive.result = r
    const n = (...c: string[]) => r.tracks.filter(x => c.includes(x.cls)).length
    void addHistory({ kind: 'ağaç', halys: n('halyomorpha_halys'), green: n('palomena_prasina', 'nezara_viridula'), other: n('diger_bocek'), eggs: n('yumurta_kumesi'), src: `canli-${Date.now()}` }, r.best_frame)
    const p = new URLSearchParams(params); p.set('canli', '1')
    nav(`/agac-tara?${p}`)
  }
  const apply = (c: object) => stream.current?.getVideoTracks()[0].applyConstraints({ advanced: [c as MediaTrackConstraintSet] }).catch(() => {})
  const share = async (s: Shot) => {
    try { await shareFile(`kokarca_canli_${s.id}.jpg`, await (await fetch(s.url)).blob(), t(`Canlı taramada ${s.count} kokarca`, `${s.count} stink bugs in a live scan`)) } catch (e) { toast((e as Error).message) }
  }

  return <>
    <h1>{t('Canlı tarama', 'Live scan')}</h1>
    <p className="lead">{t('Kamerayı dala tutup yavaşça gezdirin. Bulunan her kokarca bir kez sayılır, telefon titrer ve sayı sesli söylenir.', 'Point the camera at a branch and move slowly. Each stink bug is counted once; the phone vibrates and says the count.')}</p>
    {err && <div className="alert yüksek" role="alert" style={{ marginBottom: '1rem' }}>{err}</div>}
    <div className="split">
      <div className="grid">
        <div className={`live ${on === 'açık' ? '' : 'off'}`}>
          <video ref={video} playsInline muted />
          <canvas ref={over} onPointerDown={e => { const b = e.currentTarget.getBoundingClientRect(); eng.current?.pick((e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height) }} />
          <canvas ref={inset} className="inset" width={240} height={240} aria-label={t('Böceğin yakın görüntüsü', 'Close view of the insect')} />
          {on === 'açık' && <div className="live-count" aria-live="polite"><b>{st?.total ?? 0}</b>{t('kokarca', 'stink bugs')}</div>}
          {on === 'açık' && !!st?.hint && <div className="live-hint">{HINT[st.hint]}</div>}
          {on === 'açık' && !st && <div className="live-hint">{t('Model hazırlanıyor…', 'Loading the model…')}</div>}
          {on !== 'açık' && <button className="btn live-start" disabled={on === 'açılıyor'} onClick={start}>{on === 'açılıyor' ? t('Kamera açılıyor…', 'Opening the camera…') : t('📹 Kamerayı başlat', '📹 Start the camera')}</button>}
        </div>
        {on === 'açık' && <div className="row">
          <button className="btn" onClick={done}>{t('Bitir ve kaydet', 'Finish and save')}</button>
          <button className="btn ghost" onClick={start}>{t('Sıfırla', 'Reset')}</button>
          {caps.torch && <button className="btn ghost" aria-pressed={torch} onClick={() => { void apply({ torch: !torch }); setTorch(!torch) }}>🔦 {t('Işık', 'Light')}</button>}
          {caps.zoom && caps.zoom.max > caps.zoom.min && <label className="chk">{t('Yakınlaştır', 'Zoom')}
            <input type="range" min={caps.zoom.min} max={Math.min(caps.zoom.max, caps.zoom.min * 5)} step={caps.zoom.step || 0.1} value={zoom} onChange={e => { setZoom(+e.target.value); void apply({ zoom: +e.target.value }) }} /></label>}
        </div>}
        <div className="card row">
          <label className="chk"><input type="checkbox" checked={voice} onChange={e => { setVoice(e.target.checked); setV(e.target.checked); voiceOn.current = e.target.checked }} />🔊 {t('Sayıyı sesli söyle', 'Say the count')}</label>
          <label className="chk"><input type="checkbox" checked={mode === 'tasarruf'} onChange={e => { const m = e.target.checked ? 'tasarruf' : 'hassas'; localStorage.setItem(ECO, e.target.checked ? '1' : '0'); setMode(m); if (eng.current) eng.current.mode = m }} />🔋 {t('Pil tasarrufu', 'Battery saver')}</label>
        </div>
        {shots.length > 0 && <div className="card"><h3>📷 {t('Kendiliğinden çekilenler', 'Automatic photos')} ({shots.length})</h3>
          <p className="note">{t('Görüntü netken çekilir. Sayfadan çıkınca silinir; saklamak istediğinizi paylaşın.', 'Taken when the picture is sharp. They are deleted when you leave; share the ones you want to keep.')}</p>
          <div className="crops">{shots.map(s => <figure key={s.id}><img src={s.url} alt="" /><figcaption>{s.count} {t('kokarca', 'stink bugs')}</figcaption>
            <button className="btn ghost" onClick={() => void share(s)}>{t('Paylaş', 'Share')}</button></figure>)}</div></div>}
      </div>
      <div className="grid">
        <div className="card"><h3>{t('Son bulunan', 'Last found')}</h3>
          {last ? <p style={{ margin: 0 }}><span className="dot" style={{ background: CLASS_COLORS[last.cls] }} />#{last.id} · {last.sure ? <b>{TR[last.cls]}</b> : <><b>{t('Türü belirsiz', 'Species unclear')}</b> ({t('en çok benzeyen', 'closest')}: {TR[last.cls]})</>}</p>
            : <p className="muted" style={{ margin: 0 }}>{t('Henüz kokarca bulunmadı.', 'No stink bug yet.')}</p>}
          {st && <p className="note" style={{ marginBottom: 0 }}>{t(`${st.halys} kahverengi kokarca · ekranda ${st.visible} · ${Math.round(st.seconds)} sn · bir kare ${st.ms} ms`, `${st.halys} brown marmorated · ${st.visible} on screen · ${Math.round(st.seconds)} s · ${st.ms} ms per frame`)}</p>}</div>
        <div className="card"><h3>{t('İpuçları', 'Tips')}</h3><ul className="tips">
          <li>{t('Dala 30–60 cm yaklaşın; yaprak altlarını ve çotanakları gösterin.', 'Stay 30–60 cm away; show the undersides of leaves and the nut clusters.')}</li>
          <li>{t('Kesikli beyaz kutu henüz emin olunmayan böcektir; üç kez görülünce sayılır.', 'A dashed white box is not confirmed yet; it counts after three sightings.')}</li>
          <li>{t('Bir böceğe dokununca köşedeki pencere ona yakınlaşır.', 'Tap an insect to zoom in on it in the corner window.')}</li>
          <li>{t('“?” türü belirsiz demektir. O böceği yakından yeniden çekin ya da uzmana gösterin.', '“?” means the species is unclear. Take a closer photo or ask an expert.')}</li></ul></div>
        <div className="card note">{t('Sayı kesin değildir: yaprak arkasındaki böcek görünmez, hızlı harekette aynı böcek iki kez sayılabilir. İlaçlama kararını yalnızca bu sayıya dayandırmayın.', 'The count is not exact: hidden insects are missed and fast movement can count one twice. Do not base spraying on this number alone.')}</div>
      </div>
    </div>
  </>
}
