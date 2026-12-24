import { useEffect, useMemo, useState } from 'react'
import Player from '../components/Player'
import { call } from '../lib/account'
import { locale, t } from '../lib/i18n'
import { base, online, TIMELAPSE } from '../lib/net'

type Cam = { id: string; when: string; status: string; bright: number; hours: number; frames: string[] }
const INFO: Record<string, { level: string; text: string }> = {
  'çalışıyor': { level: 'düşük', text: t('Kamera düzenli görüntü gönderiyor.', 'The camera is sending pictures as expected.') },
  sessiz: { level: 'yüksek', text: t('Beklenen sürede görüntü gelmedi. Pili, interneti ve bilgisayarı kontrol edin.', 'No picture arrived in time. Check the battery, the internet and the computer.') },
  'karanlık': { level: 'orta', text: t('Görüntü çok karanlık. Gece çekimiyse normaldir; gündüzse merceği kontrol edin.', 'The picture is very dark. Normal at night; in daytime check the lens.') },
  'kapalı': { level: 'yüksek', text: t('Görüntüde ayrıntı yok: mercek örtülü ya da kirli olabilir.', 'No detail in the picture: the lens may be covered or dirty.') },
  'bulanık': { level: 'orta', text: t('Görüntü bulanık. Merceği silin, kameranın sallanmadığından emin olun.', 'The picture is blurry. Clean the lens and fix the camera firmly.') },
  'donmuş': { level: 'yüksek', text: t('Aynı görüntü yeniden geldi: kamera donmuş olabilir.', 'The same picture came again: the camera may be frozen.') },
}
const stamp = (s: string) => new Date(`${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}T${s.slice(9, 11)}:${s.slice(11, 13)}`).toLocaleString(locale(), { dateStyle: 'short', timeStyle: 'short' })

function CamCard({ c }: { c: Cam }) {
  const frames = useMemo(() => c.frames.map(f => ({ url: `${base()}/api/cameras/${c.id}/${f}.jpg`, label: stamp(f) })), [c])
  const i = INFO[c.status] ?? INFO.sessiz
  return <div className="card"><div className="row" style={{ justifyContent: 'space-between' }}><h2 style={{ margin: 0 }}>{c.id}</h2><span className={`badge b-${i.level}`}>{c.status}</span></div>
    <p>{i.text}</p><Player frames={frames} alt={c.id} /></div>
}
export default function Cameras() {
  const [cams, setCams] = useState<Cam[] | null>(null), [err, setErr] = useState('')
  const [lapse, setLapse] = useState<{ frames: { n: number; date: string; halys: number }[] } | null>(null)
  useEffect(() => {
    if (online()) call<Cam[]>('/api/cameras').then(setCams).catch(e => setErr((e as Error).message))
    fetch(TIMELAPSE.list).then(r => r.ok ? r.json() : null).then(setLapse).catch(() => {})
  }, [])
  const frames = useMemo(() => lapse?.frames.map(f => ({ url: TIMELAPSE.frame(f.n), label: t(`${new Date(f.date).toLocaleDateString('tr-TR')} (benzetim tarihi) · tuzakta ${f.halys} kahverengi kokarca`, `${new Date(f.date).toLocaleDateString('en-GB')} (simulated date) · ${f.halys} brown marmorated stink bugs`) })) ?? [], [lapse])
  return <>
    <h1>{t('Kameralar', 'Cameras')}</h1>
    <p className="lead">{t('Bahçedeki sabit kameraların çalışıp çalışmadığını görün, tuzağın günler içinde nasıl dolduğunu izleyin.', 'See whether your fixed cameras work and watch how a trap fills up over the days.')}</p>
    {err && <div className="alert yüksek">{err}</div>}
    <div className="split"><div className="grid">
      {cams?.map(c => <CamCard key={c.id} c={c} />)}
      {(!cams || !cams.length) && <div className="card"><h2>{t('Kendi kameranız', 'Your own camera')}</h2>
        <p className="muted">{online() ? t('Henüz kamera eklenmedi. Kameranın bağlı olduğu bilgisayarda proje klasöründe şu komutu çalıştırın:', 'No camera yet. Run this in the project folder on the computer the camera is connected to:') : t('Kamera durumu için Ayarlar’dan sunucuya bağlanın.', 'Connect to the server in Settings to see camera status.')}</p>
        {online() && <><pre className="code">python tools/kamera_gonder.py --ad TUZAK-1 --saat 6</pre><p className="note">{t('Takılı kameradan altı saatte bir kare çekip bu sunucuya yollar. Klasöre kare yazan bir tuzak kamerası için --klasor seçeneği vardır.', 'Takes a picture every six hours and sends it to this server. Use --klasor for trap cameras that write files to a folder.')}</p></>}</div>}
    </div><div className="grid">
      {frames.length > 0 && <div className="card"><h2>{t('Zaman atlamalı tuzak görüntüsü', 'Trap time-lapse')}</h2><Player frames={frames} alt={t('Tuzak', 'Trap')} />
        <p className="note">{t('Projedeki gerçek tuzak kareleridir. Çekim tarihleri bilinmediği için tarihler benzetimdir, sayılar etiketlerden gelir.', 'Real trap pictures from the project. The dates are simulated because the real ones are unknown; the counts come from the labels.')}</p></div>}
      <div className="card"><h3>{t('Durumlar', 'Status')}</h3><ul className="tips">{Object.entries(INFO).map(([k, v]) => <li key={k}><b>{k}</b>: {v.text}</li>)}</ul>
        <p className="note">{t('Sınırlar örnektir; projedeki 523 tuzak karesinin hiçbiri yanlışlıkla karanlık, kapalı ya da bulanık sayılmadı. Gerçek arızalı kamerada denenmedi.', 'The limits are examples; none of the 523 trap pictures was wrongly marked. Not tried on a really faulty camera.')}</p></div>
    </div></div></>
}
