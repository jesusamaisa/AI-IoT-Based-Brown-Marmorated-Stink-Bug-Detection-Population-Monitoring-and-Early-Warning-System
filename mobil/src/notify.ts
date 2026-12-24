/** Telefon bildirimleri. Firebase hesabı gerekmez: uygulama açıkken yerel bildirim, kapalıyken 6 saatte bir
 *  arka plan betiği (public/runners/risk.js) sunucudaki uyarılara bakar. Ayrıca haftalık tarama hatırlatması. */
import { LocalNotifications } from '@capacitor/local-notifications'
import { BackgroundRunner } from '@capacitor/background-runner'
import { api, type AlertItem } from './api'
import { authHeaders } from './lib/account'
import { weekly, weeklyText } from './lib/weekly'
import { getForceOffline, getServer, isNative } from './platform'

const K = { on: 'kokarca.bildirim', week: 'kokarca.haftalik', report: 'kokarca.haftalikRapor', sent: 'kokarca.bildirilen' }
const LABEL = 'com.kokarca.dedektor.risk', WEEKLY_ID = 2001, REPORT_ID = 2002
export const getNotify = () => localStorage.getItem(K.on) === '1'
export const getReport = () => localStorage.getItem(K.report) === '1'
export const getWeekly = () => localStorage.getItem(K.week) === '1'
const sent = (): string[] => { try { return JSON.parse(localStorage.getItem(K.sent) ?? '[]') } catch { return [] } }
const markSent = (keys: string[]) => localStorage.setItem(K.sent, JSON.stringify([...new Set([...sent(), ...keys])].slice(-300)))

async function permission(): Promise<boolean> {
  if ((await LocalNotifications.checkPermissions()).display === 'granted') return true
  return (await LocalNotifications.requestPermissions()).display === 'granted'
}

/** Arka plan betiğine sunucu adresini ve hangi uyarıların zaten bildirildiğini yazar. */
export async function syncRunner() {
  if (!isNative) return
  await BackgroundRunner.dispatchEvent({ label: LABEL, event: 'ayar',
    details: { server: getForceOffline() ? '' : getServer(), on: getNotify(), auth: authHeaders().Authorization ?? '', seen: sent() } }).catch(() => {})
}

/** Uyarı bildirimlerini açar/kapatır; izin verilmezse false döner. */
export async function setNotify(on: boolean): Promise<boolean> {
  if (on && !(await permission())) return false
  localStorage.setItem(K.on, on ? '1' : '0')
  // Açıldığı andaki uyarılar uygulamada zaten görünüyor; yalnızca bundan sonrakiler bildirilsin
  if (on) await api.alerts().then(r => markSent(r.alerts.map(a => a.key))).catch(() => {})
  await syncRunner()
  return true
}

/** Her pazar 09:00'da "ağaçları tara" hatırlatması */
export async function setWeekly(on: boolean): Promise<boolean> {
  if (on && !(await permission())) return false
  localStorage.setItem(K.week, on ? '1' : '0')
  await LocalNotifications.cancel({ notifications: [{ id: WEEKLY_ID }] }).catch(() => {})
  if (on) await LocalNotifications.schedule({ notifications: [{ id: WEEKLY_ID, isExactNotification: false, title: 'Haftalık kokarca taraması',
    body: 'Bahçenizden birkaç ağacı "Ağaç tara" ile çekip sayımı kaydedin.', schedule: { on: { weekday: 1, hour: 9, minute: 0 }, allowWhileIdle: true } }] })
  return true
}

/** Her pazar 19:00'da haftalık rapor. Metin, uygulamanın son açıldığı andaki kayıtlardan hazırlanır; dokununca güncel rapor açılır. */
export async function setReport(on: boolean): Promise<boolean> {
  if (on && !(await permission())) return false
  localStorage.setItem(K.report, on ? '1' : '0')
  await LocalNotifications.cancel({ notifications: [{ id: REPORT_ID }] }).catch(() => {})
  if (!on) return true
  const list = await api.orchards().catch(() => []), o = list.find(x => x.id === Number(localStorage.getItem('kokarca.seciliBahce'))) ?? list[0]
  const text = o ? weeklyText(o.name, weekly(o, (await api.orchard(o.id)).scans, await api.events(o.id))) : 'Bahçenizi ekleyince haftalık rapor burada özetlenir.'
  await LocalNotifications.schedule({ notifications: [{ id: REPORT_ID, isExactNotification: false, title: 'Haftalık kokarca raporu', body: text, largeBody: text,
    extra: { yol: '/haftalik' }, schedule: { on: { weekday: 1, hour: 19, minute: 0 }, allowWhileIdle: true } }] })
  return true
}
export const onNotificationTap = (go: (path: string) => void) => LocalNotifications.addListener('localNotificationActionPerformed', a => { const p = (a.notification.extra as { yol?: string } | null)?.yol; if (p) go(p) })

/** Uygulama açıldığında / öne geldiğinde: yeni uyarı varsa bildirim. */
export async function checkNow() {
  if (!isNative) return
  if (getReport()) await setReport(true).catch(() => {}) // özet güncel kalsın
  if (!getNotify()) return
  const r = await api.alerts().catch(() => null)
  const fresh = (r?.alerts ?? []).filter((a: AlertItem) => !sent().includes(a.key))
  if (fresh.length) {
    const a = fresh[0]
    // isExactNotification: false → Android'in "Alarmlar ve hatırlatıcılar" ayar sayfası açılmasın; dakikası dakikasına zaman gerekmez
    const ok = await LocalNotifications.schedule({ notifications: [{ id: 1001, isExactNotification: false, title: a.title,
      body: (a.simulated ? '(simüle veri) ' : '') + a.text + (fresh.length > 1 ? ` Ve ${fresh.length - 1} uyarı daha.` : '') }] }).then(() => true, () => false)
    if (ok) markSent(fresh.map(x => x.key)) // gösterilemediyse bir sonraki açılışta yeniden denensin
  }
  await syncRunner()
}
