/** Bu cihaza ait tercihler: tema, yazı boyutu, ilçe. */
export type Theme = 'sistem' | 'açık' | 'koyu'
const K = { theme: 'kokarca.tema', big: 'kokarca.buyukYazi', place: 'kokarca.ilce', buzz: 'kokarca.titresim' }
const mq = window.matchMedia('(prefers-color-scheme: dark)')

export const getTheme = () => (localStorage.getItem(K.theme) as Theme | null) ?? 'sistem'
export const getBig = () => localStorage.getItem(K.big) === '1'
export const getBuzz = () => localStorage.getItem(K.buzz) !== '0'
export const getPlace = () => localStorage.getItem(K.place) ?? 'DUZ-01'
export const setPlace = (id: string) => localStorage.setItem(K.place, id)
export const setBuzz = (v: boolean) => localStorage.setItem(K.buzz, v ? '1' : '0')
export function setTheme(t: Theme) { localStorage.setItem(K.theme, t); applyPrefs() }
export function setBig(v: boolean) { localStorage.setItem(K.big, v ? '1' : '0'); applyPrefs() }

export function applyPrefs() {
  const t = getTheme(), el = document.documentElement
  el.dataset.theme = t === 'koyu' || (t === 'sistem' && mq.matches) ? 'dark' : 'light'
  el.dataset.font = getBig() ? 'big' : 'normal'
}
mq.addEventListener('change', applyPrefs)
applyPrefs()

/** Bu cihazdaki bütün uygulama kayıtlarını siler (sunucudaki bahçelere dokunmaz). */
export function clearDevice() {
  for (const k of Object.keys(localStorage)) if (k.startsWith('kokarca.')) localStorage.removeItem(k)
}
