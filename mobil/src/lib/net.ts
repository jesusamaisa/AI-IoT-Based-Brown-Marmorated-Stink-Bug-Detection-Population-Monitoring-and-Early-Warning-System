/** Sunucuya erişim (telefon): adres Ayarlar'dan gelir, sunucu yoksa çevrimdışı kopya kullanılır. */
import { apiBase, getMode, local } from '../platform'
export const base = apiBase
export const online = () => getMode() === 'server'
/** Zaman atlamalı kareler uygulamanın içindedir */
export const TIMELAPSE = { list: local('offline/timelapse/liste.json'), frame: (n: number) => local(`offline/timelapse/${String(n).padStart(3, '0')}.jpg`) }
