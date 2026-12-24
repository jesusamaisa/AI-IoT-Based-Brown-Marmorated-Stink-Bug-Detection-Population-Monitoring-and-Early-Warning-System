import { Fragment, useEffect, useRef, useState } from 'react'
import { NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { App as CapApp } from '@capacitor/app'
import { StatusBar, Style } from '@capacitor/status-bar'
import { SplashScreen } from '@capacitor/splash-screen'
import { api } from './api'
import { getForceOffline, getMode, getServer, isNative, onMode, probe, type Mode } from './platform'
import Alerts from './components/Alerts'
import Intro from './components/Intro'
import ModeBadge from './components/ModeBadge'
import Toasts, { toast } from './components/Toast'
import { NAV, titleOf } from './nav'
import { checkNow, onNotificationTap } from './notify'
import Cameras from './pages/Cameras'
import Expert from './pages/Expert'
import Weekly from './pages/Weekly'
import { refreshAsks } from './lib/expert'
import { t } from './lib/i18n'
import { startSync } from './offline/sync'
import Assistant from './pages/Assistant'
import Detect from './pages/Detect'
import Guide from './pages/Guide'
import History from './pages/History'
import Journal from './pages/Journal'
import LiveScan from './pages/LiveScan'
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

const BOTTOM = [{ to: '/', label: t('Bugün', 'Today'), icon: '🏠' }, { to: '/tespit', label: t('Tespit', 'Detect'), icon: '🔍' }, { to: '/canli', label: t('Canlı', 'Live'), icon: '📹' }, { to: '/bahce', label: t('Bahçe', 'Orchard'), icon: '🧭' }]
const PATHS = new Set(NAV.flatMap(g => g.items).map(n => n.to))

export default function App() {
  const [health, setHealth] = useState<{ detector: string | null; classifier: string | null } | null>(null)
  const [open, setOpen] = useState(false)
  const [mode, setM] = useState<Mode>(getMode())
  const loc = useLocation()
  const nav = useNavigate()
  useEffect(() => onMode(setM), [])
  useEffect(() => { api.health().then(setHealth).catch(() => setHealth(null)) }, [mode])
  useEffect(() => { setOpen(false); document.querySelector('.main')?.scrollTo(0, 0); window.scrollTo(0, 0) }, [loc.pathname])

  // Eşitleme ve bekleyen uzman soruları
  useEffect(() => {
    startSync()
    const h = (e: Event) => toast(`Eşitlendi: ${(e as CustomEvent<number>).detail} yeni kayıt geldi`)
    window.addEventListener('kokarca-esitlendi', h)
    return () => window.removeEventListener('kokarca-esitlendi', h)
  }, [])
  useEffect(() => { if (mode === 'server') refreshAsks().catch(() => {}) }, [mode])

  // İnternet geri gelince ya da uygulama öne gelince sunucuya yeniden bağlanmayı dene
  useEffect(() => {
    const again = () => { if (getMode() === 'offline' && getServer() && !getForceOffline()) void probe().then(m => { if (m === 'server') toast('Sunucuya yeniden bağlanıldı') }) }
    const lost = () => { if (getMode() === 'server') void probe() } // ağ kesilince rozet beklemeden değişsin
    window.addEventListener('online', again); window.addEventListener('offline', lost)
    const h = isNative ? CapApp.addListener('appStateChange', st => { if (st.isActive) again() }) : null
    return () => { window.removeEventListener('online', again); window.removeEventListener('offline', lost); void h?.then(x => x.remove()) }
  }, [])

  // Simgeye uzun basınca çıkan kısayollar: kokarca://ac/tespit
  useEffect(() => {
    if (!isNative) return
    const open = (u?: string) => { const p = u?.startsWith('kokarca://ac/') ? `/${u.slice(13)}` : ''; if (PATHS.has(p)) nav(p) }
    if (!sessionStorage.getItem('kisayol')) { sessionStorage.setItem('kisayol', '1'); void CapApp.getLaunchUrl().then(r => open(r?.url)) }
    const h = CapApp.addListener('appUrlOpen', e => open(e.url)), n = onNotificationTap(p => { if (PATHS.has(p)) nav(p) })
    return () => { void h.then(x => x.remove()); void n.then(x => x.remove()) }
  }, [nav])

  // Sayfanın en üstünde aşağı çekince yenile
  const [pull, setPull] = useState(0), [tick, setTick] = useState(0), start = useRef<number | null>(null)
  const down = (e: React.TouchEvent) => {
    const t = e.target as HTMLElement
    start.current = window.scrollY <= 0 && e.touches.length === 1 && !t.closest('.leaflet-container, .orchard-wrap, input, textarea, select, .chat') ? e.touches[0].clientY : null
  }
  const move = (e: React.TouchEvent) => { if (start.current !== null) setPull(window.scrollY > 0 ? 0 : Math.max(0, Math.min(110, (e.touches[0].clientY - start.current) * 0.45))) }
  const up = () => {
    if (pull >= 70) { // sayfa hemen yenilenir; sunucu denemesi arkada kalır, geç biterse ekrandaki sonucu silmez
      setTick(x => x + 1); toast('Yenilendi'); if (getServer()) void probe()
    }
    start.current = null; setPull(0)
  }

  // Açılışta ve uygulama öne geldiğinde yeni risk uyarısı var mı bak
  useEffect(() => {
    if (!isNative) return
    void checkNow()
    const h = CapApp.addListener('appStateChange', st => { if (st.isActive) void checkNow() })
    return () => { h.then(x => x.remove()) }
  }, [mode])

  // Android: durum çubuğu, açılış ekranı ve geri tuşu
  useEffect(() => {
    if (!isNative) return
    StatusBar.setStyle({ style: Style.Dark }).catch(() => {})
    StatusBar.setBackgroundColor({ color: '#2b2118' }).catch(() => {})
    SplashScreen.hide().catch(() => {})
  }, [])
  useEffect(() => {
    if (!isNative) return
    const h = CapApp.addListener('backButton', () => {
      if (open) setOpen(false)
      else if (loc.pathname !== '/') nav(-1)
      else CapApp.minimizeApp()
    })
    return () => { h.then(x => x.remove()) }
  }, [open, loc.pathname, nav])

  return (
    <div className={`shell ${open ? 'drawer-open' : ''}`}>
      <header className="topbar">
        <button className="burger" aria-label="Menü" onClick={() => setOpen(!open)}><span /><span /><span /></button>
        <img src="/favicon.svg" width={26} height={26} alt="" />
        <b className="topbar-title">{titleOf(loc.pathname)}</b>
        <ModeBadge />
      </header>
      <div className="scrim" onClick={() => setOpen(false)} />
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
          <ModeBadge /><br />
          {health ? <>Model: <b>{health.detector ?? 'yok'}</b><br />Tür: <b>{health.classifier ?? 'yok (çevrimdışı)'}</b></> : 'API bağlantısı yok'}
        </div>
      </aside>
      <main className="main" onTouchStart={down} onTouchMove={move} onTouchEnd={up} onTouchCancel={() => { start.current = null; setPull(0) }}>
        {pull > 8 && <div className="pull" style={{ height: pull }}>{pull >= 70 ? 'Yenilemek için bırakın' : 'Yenilemek için çekin'}</div>}
        {loc.pathname !== '/bahce-raporu' && <Alerts key={`${mode}${tick}`} />}
        <Routes key={tick}>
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
      <nav className="bottomnav" aria-label="Alt menü">
        {BOTTOM.map(n => <NavLink key={n.to} to={n.to} end={n.to === '/'}><span aria-hidden>{n.icon}</span>{n.label}</NavLink>)}
        <button onClick={() => setOpen(true)}><span aria-hidden>☰</span>{t('Menü', 'Menu')}</button>
      </nav>
      <Toasts />
      <Intro />
    </div>
  )
}
