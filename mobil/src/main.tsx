import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import 'leaflet/dist/leaflet.css'
import './index.css'
import './mobile.css'
import './lib/prefs'
import App from './App.tsx'
import { getMode, probe } from './platform'

// Önce sunucu var mı bak (en çok 3,5 sn), sonra arayüzü çiz. Çevrimdışıysa tespit modelini arka planda yükle.
probe().finally(() => {
  if (getMode() === 'offline') import('./offline/detector').then(m => m.warmup())
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </StrictMode>,
  )
})
