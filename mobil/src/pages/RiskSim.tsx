import { useEffect, useState } from 'react'
import { api, figureUrl, RISK_COLORS } from '../api'

export default function RiskSim() {
  const [new7, setNew7] = useState(12)
  const [gen, setGen] = useState(1.1)
  const [t, setT] = useState(23)
  const [r, setR] = useState<{ risk: number; label: string } | null>(null)

  useEffect(() => {
    const h = setTimeout(() => { api.fuzzy(new7, gen, t).then(setR).catch(() => setR(null)) }, 150)
    return () => clearTimeout(h)
  }, [new7, gen, t])

  const pct = r ? r.risk : 0
  return (
    <>
      <h1>Bulanık mantık risk simülatörü</h1>
      <p className="lead">Risk skoru üç girdiden Mamdani tipi bulanık çıkarımla hesaplanır. Kaydırıcıları değiştirip kuralların
        nasıl tepki verdiğini görün. Aynı sistem tuzak izleme sayfasındaki günlük riski üretir.</p>
      <div className="split">
        <div className="card grid">
          <label>Son 7 günde yakalanan yeni kahverengi kokarca: <b>{new7}</b>
            <input style={{ width: '100%' }} type="range" min={0} max={80} value={new7} onChange={e => setNew7(+e.target.value)} /></label>
          <label>Kuşak (birikmiş gün-derece ÷ 537,6): <b>{gen.toFixed(2)}</b>
            <input style={{ width: '100%' }} type="range" min={0} max={3} step={0.05} value={gen} onChange={e => setGen(+e.target.value)} /></label>
          <label>Son 7 günün ortalama sıcaklığı: <b>{t} °C</b>
            <input style={{ width: '100%' }} type="range" min={0} max={35} step={0.5} value={t} onChange={e => setT(+e.target.value)} /></label>
          <div>
            <div style={{ height: 22, borderRadius: 99, background: 'linear-gradient(90deg,#2e7d32 0%,#2e7d32 35%,#c98a00 35%,#c98a00 60%,#c62828 60%)', position: 'relative' }}>
              <div style={{ position: 'absolute', left: `calc(${pct}% - 2px)`, top: -6, width: 4, height: 34, background: '#111', borderRadius: 2 }} />
            </div>
            <div className="row" style={{ justifyContent: 'space-between' }} ><span className="note">0</span><span className="note">35</span><span className="note">60</span><span className="note">100</span></div>
          </div>
          <div className="card stat" style={{ borderColor: r ? RISK_COLORS[r.label] : undefined }}>
            <span className="v" style={{ color: r ? RISK_COLORS[r.label] : undefined }}>{r ? r.risk.toFixed(1) : '…'}</span>
            <span className="l">Risk skoru – <b>{r?.label}</b></span>
          </div>
        </div>
        <div className="card">
          <h2>Kural tabanı</h2>
          <ol style={{ paddingLeft: '1.2rem', margin: 0 }} className="muted">
            <li>Tuzak <b>çok</b> → risk <b>yüksek</b></li>
            <li>Tuzak <b>orta</b> ve kuşak <b>ergin</b> → <b>yüksek</b></li>
            <li>Tuzak <b>orta</b> ve kuşak <b>ilk</b> → <b>orta</b></li>
            <li>Tuzak <b>orta</b> ve sıcaklık <b>soğuk</b> → <b>orta</b></li>
            <li>Tuzak <b>orta</b> ve kuşak <b>kışlak</b> → <b>orta</b></li>
            <li>Tuzak <b>az</b>, kuşak <b>ergin</b>, sıcaklık <b>sıcak</b> → <b>orta</b></li>
            <li>Tuzak <b>az</b>, kuşak <b>ergin</b>, sıcaklık <b>ılık</b> → <b>orta</b></li>
            <li>Tuzak <b>az</b> ve kuşak <b>ilk</b> → <b>düşük</b></li>
            <li>Tuzak <b>az</b> ve kuşak <b>kışlak</b> → <b>düşük</b></li>
            <li>Tuzak <b>az</b> ve sıcaklık <b>soğuk</b> → <b>düşük</b></li>
            <li>Kuşak <b>kışlak</b> ve sıcaklık <b>soğuk</b> → <b>düşük</b></li>
          </ol>
          <p className="note">Durulaştırma: ağırlık merkezi (centroid). Üyelik fonksiyonları:</p>
          <img src={figureUrl('fuzzy_membership.png')} alt="üyelik fonksiyonları" style={{ width: '100%' }} />
        </div>
      </div>
    </>
  )
}
