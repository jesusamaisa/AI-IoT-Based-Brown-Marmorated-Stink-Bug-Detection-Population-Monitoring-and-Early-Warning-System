import { Fragment, useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api } from './api'
import Alerts from './components/Alerts'
import Toasts from './components/Toast'
import { NAV, titleOf } from './nav'
import Cameras from './pages/Cameras'
import Expert from './pages/Expert'
import LiveScan from './pages/LiveScan'
import Weekly from './pages/Weekly'
import Assistant from './pages/Assistant'
import Detect from './pages/Detect'
import Guide from './pages/Guide'
import History from './pages/History'
import Journal from './pages/Journal'
import Labeling from './pages/Labeling'
import Orchard from './pages/Orchard'
import OrchardReport from './pages/OrchardReport'
import Region from './pages/Region'
import Species from './pages/Species'
import Results from './pages/Results'
import RiskMap from './pages/RiskMap'
import RiskSim from './pages/RiskSim'
import Settings from './pages/Settings'
import Today from './pages/Today'
import Traps from './pages/Traps'
import TreeScan from './pages/TreeScan'

export default function App() {
  const [health, setHealth] = useState<{ detector: string | null; classifier: string | null } | null>(null)
  useEffect(() => { api.health().then(setHealth).catch(() => setHealth(null)) }, [])
  const loc = useLocation()
  useEffect(() => { document.title = `${titleOf(loc.pathname)} · Kokarca Dedektörü`; window.scrollTo(0, 0) }, [loc.pathname])
  return (
    <div className="shell">
      <aside className="side">
        <div className="brand">
          <img src="/favicon.svg" width={30} height={30} alt="" />
          <div>Kokarca Dedektörü<small>Fındık bahçesi izleme sistemi</small></div>
        </div>
        {NAV.map(g => <Fragment key={g.group}><div className="navgroup">{g.group}</div>
          {g.items.map(n => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'}>
              <span aria-hidden>{n.icon}</span>{n.label}
            </NavLink>
          ))}</Fragment>)}
        <div className="foot">
          {health ? <>Model: <b>{health.detector ?? 'yok'}</b><br />Tür: <b>{health.classifier ?? 'yok'}</b></> : 'API bağlantısı yok'}
        </div>
      </aside>
      <main className="main">
        {loc.pathname !== '/bahce-raporu' && <Alerts />}
        <Routes>
          <Route path="/" element={<Today />} />
          <Route path="/tespit" element={<Detect />} />
          <Route path="/gunluk" element={<Journal />} />
          <Route path="/gecmis" element={<History />} />
          <Route path="/bahce-raporu" element={<OrchardReport />} />
          <Route path="/kilavuz" element={<Guide />} />
          <Route path="/agac-tara" element={<TreeScan />} />
          <Route path="/canli" element={<LiveScan />} />
          <Route path="/haftalik" element={<Weekly />} />
          <Route path="/kameralar" element={<Cameras />} />
          <Route path="/uzman" element={<Expert />} />
          <Route path="/bahce" element={<Orchard />} />
          <Route path="/tuzaklar" element={<Traps />} />
          <Route path="/turler" element={<Species />} />
          <Route path="/duzce-sakarya" element={<Region />} />
          <Route path="/harita" element={<RiskMap />} />
          <Route path="/risk" element={<RiskSim />} />
          <Route path="/asistan" element={<Assistant />} />
          <Route path="/sonuclar" element={<Results />} />
          <Route path="/etiketleme" element={<Labeling />} />
          <Route path="/ayarlar" element={<Settings />} />
          <Route path="*" element={<Today />} />
        </Routes>
      </main>
      <Toasts />
    </div>
  )
}
