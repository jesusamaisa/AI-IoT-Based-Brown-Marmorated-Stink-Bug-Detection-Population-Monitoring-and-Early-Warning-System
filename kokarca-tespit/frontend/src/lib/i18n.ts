/** Dil: Türkçe asıl dildir; İngilizce menü, Bugün, canlı kamera ve yeni sayfalarda vardır, öteki sayfalar Türkçe kalır. */
export type Lang = 'tr' | 'en'
const K = 'kokarca.dil'
let lang: Lang = localStorage.getItem(K) === 'en' ? 'en' : 'tr'
export const getLang = () => lang
/** Bütün ekran yeni dille çizilsin diye sayfa yeniden yüklenir. */
export function setLang(l: Lang) { localStorage.setItem(K, l); lang = l; window.location.reload() }
export const t = (tr: string, en: string) => lang === 'en' ? en : tr
export const locale = () => lang === 'en' ? 'en-GB' : 'tr-TR'
document.documentElement.lang = lang
