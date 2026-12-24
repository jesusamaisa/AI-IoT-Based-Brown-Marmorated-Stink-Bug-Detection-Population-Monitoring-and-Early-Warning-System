import { addLocalReport, fuzzyOffline, json, localReports, type Report } from './offline/data'
import { localAlerts, localOrchards } from './offline/orchard'
import { authHeaders } from './lib/account'
import type { Season } from './lib/plan'
import { apiBase, getMode, local, setMode, trapModel } from './platform'

export type Detection = {
  x1: number; y1: number; x2: number; y2: number
  det_class: string; det_conf: number
  species: string | null; species_conf: number | null; species_top3: [string, number][]
  cls: string; label_tr: string
}

export type DetectResponse = {
  detections: Detection[]
  summary: { counts: Record<string, number>; counts_tr: Record<string, number>; kokarca_total: number; alert_level: string; advice: string }
  info: { det_ms: number; total_ms: number; model: string; classifier: string | null; sahi: boolean; imgsz: number }
  width: number; height: number; image: string; cam?: string
}

export type Trap = {
  trap_id: string; trap_name: string; region: string; lat: number; lon: number; elevation: number
  new_halys: number; new_7d: number; cum_dd: number; generation: number; tmean_7d: number
  risk: number; risk_label: string; source: string
}

export type SeriesPoint = {
  date: string; new_halys: number; new_7d: number; cum_dd: number; generation: number
  temperature_2m_mean: number; relative_humidity_2m_mean: number; precipitation_sum: number
  risk: number; risk_label: string; source: string
}

export type Source = { id: number; title: string; heading: string; text: string; source: string; score: number }
export type AskResponse = { answer: string; sources: Source[]; mode: string; note?: string }

export type TreeInfo = { model: string | null; default_conf: number; results: unknown }
export type TreeTrack = { id: number; cls: string; label_tr: string; conf: number; hits: number; first: number; last: number; crop: string | null; size?: number; unsure?: boolean }
export type TreeScanResponse = {
  kind: 'video' | 'photos'; summary: { counts: Record<string, number>; counts_tr: Record<string, number>; kokarca_total: number }
  tracks: TreeTrack[]; best_frame: string | null; frames: number; seconds: number; naive_sum: number; timeline: { t: number; visible: number }[]
}
export type OrchardRow = { id: number; created: string; name: string; rows: number; cols: number; lat: number | null; lon: number | null; n_scans: number; last_scan: string | null }
export type ScanIn = { row: number; col: number; halys: number; green: number; other: number; eggs: number; source: string; note: string }
export type ScanRow = ScanIn & { id: number; orchard_id: number; created: string }
export type OrchardIn = { name: string; rows: number; cols: number }
export type EventKind = 'tuzak' | 'mücadele' | 'gözlem'
export type EventIn = { date: string; kind: EventKind; row: number | null; col: number | null; count: number | null; note: string }
export type EventRow = EventIn & { id: number; orchard_id: number }
export type OrchardBackup = { name: string; created: string; rows: number; cols: number; lat: number | null; lon: number | null
  scans: (ScanIn & { created: string })[]; events: EventIn[] }
export type Backup = { app: 'kokarca'; version: 1; created?: string; orchards: OrchardBackup[] }
export type Restored = { orchards: number; scans: number; events: number }
export type AlertItem = { key: string; kind: string; level: string; title: string; text: string; simulated: boolean }

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `${r.status}`
    try { const d = (await r.json()).detail; msg = typeof d === 'string' ? d : d ? 'gönderilen bilgi geçersiz' : msg } catch { /* boş */ }
    throw new Error(msg)
  }
  return r.json() as Promise<T>
}

/** Sunucu modunda sunucuya, çevrimdışında gömülü veriye gider. Sunucuya ulaşılamazsa çevrimdışına düşer. */
async function route<T>(server: () => Promise<T>, offline: () => Promise<T>): Promise<T> {
  if (getMode() === 'server') {
    try { return await server() } catch (e) {
      if (!(e instanceof TypeError)) throw e // HTTP hatası: sunucu var, hatayı göster
      setMode('offline') // ağ hatası: sunucu yok
    }
  }
  return offline()
}
const get = <T,>(path: string) => () => fetch(apiBase() + path, { headers: authHeaders() }).then(j<T>)
const post = <T,>(path: string, body: unknown) => () =>
  fetch(apiBase() + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(j<T>)

type Sample = { id: string; kind: string; condition: string; url: string }
type TrapsResp = { date: string; dates: string[]; traps: Trap[] }
type SeriesResp = { trap_id: string; series: SeriesPoint[]; frames: Record<string, number | string>[] }
type Gbif = { species: string; country: string; lat: number; lon: number; date: string; locality: string }[]
type LabelingResp = { manual: number; total: number; by_kind: Record<string, { done: number; total: number }> }

/** Şekil (grafik) adresi: sunucu modunda API'den, çevrimdışında uygulamanın içinden. */
export const figureUrl = (name: string) => getMode() === 'server' ? `${apiBase()}/api/figures/${name}` : local(`offline/figures/${name}`)

export const api = {
  health: () => route(get<{ ok: boolean; detector: string | null; classifier: string | null; default_conf?: number }>('/api/health'),
    async () => ({ ok: true, detector: `${trapModel().name} (cihazda)`, classifier: null, default_conf: trapModel().conf })),
  samples: () => route(
    () => fetch(apiBase() + '/api/samples').then(j<Sample[]>).then(ss => ss.map(s => ({ ...s, url: apiBase() + s.url }))),
    () => json<Sample[]>('samples.json').then(ss => ss.map(s => ({ ...s, url: local(s.url) })))),
  detect: (opts: { file?: File; sampleId?: string; conf?: number; sahi: boolean; classify: boolean; cam: boolean }) => route(
    () => {
      const fd = new FormData()
      if (opts.file) fd.append('file', opts.file)
      if (opts.sampleId) fd.append('sample_id', opts.sampleId)
      if (opts.conf !== undefined) fd.append('conf', String(opts.conf))
      fd.append('sahi', String(opts.sahi))
      fd.append('classify', String(opts.classify))
      fd.append('cam', String(opts.cam))
      return fetch(apiBase() + '/api/detect', { method: 'POST', body: fd }).then(j<DetectResponse>)
    },
    async () => {
      const { detectOnDevice } = await import('./offline/detector')
      let blob: Blob
      if (opts.file) blob = opts.file
      else blob = await fetch(local(`offline/samples/${opts.sampleId}.jpg`)).then(r => r.blob())
      return detectOnDevice(blob, opts.conf)
    }),
  traps: (date?: string) => route(get<TrapsResp>('/api/traps' + (date ? `?date=${date}` : '')),
    async () => {
      const t = await json<{ latest: string; dates: string[]; by_date: Record<string, Trap[]> }>('traps.json')
      const d = date && t.by_date[date] ? date : t.latest
      return { date: d, dates: t.dates, traps: t.by_date[d] }
    }),
  series: (id: string) => route(get<SeriesResp>(`/api/traps/${id}/series`), () => json<SeriesResp>(`series/${id}.json`)),
  gbif: () => route(get<Gbif>('/api/gbif'), () => json<Gbif>('gbif.json')),
  fuzzy: (new7: number, generation: number, tmean7: number) =>
    route(get<{ risk: number; label: string }>(`/api/fuzzy?new7=${new7}&generation=${generation}&tmean7=${tmean7}`),
      () => fuzzyOffline(new7, generation, tmean7)),
  ask: (question: string, context?: string) => route(post<AskResponse>('/api/ask', { question, context }),
    () => import('./offline/rag').then(m => m.askOffline(question))),
  reports: () => route(get<Report[]>('/api/reports'),
    async () => [...localReports(), ...await json<Report[]>('reports.json')]),
  addReport: (r: { lat: number; lon: number; species: string; count: number; note: string }) =>
    route(post<{ ok: boolean }>('/api/reports', r), async () => { addLocalReport(r); return { ok: true } }),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  results: () => route(get<any>('/api/results'), () => json<any>('results.json')),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  region: () => route(get<any>('/api/region'), () => json<any>('region.json')),
  // Ağaç tarama: sunucu varsa orada (daha büyük model), yoksa telefonda
  treeInfo: () => route(get<TreeInfo>('/api/tree/info'), async () => ({ model: 'agac_yolo11n (cihazda)', default_conf: 0.45, results: null })),
  treeScan: (files: File[], conf: number, onProgress?: (p: number) => void) => route(
    () => {
      const fd = new FormData()
      files.forEach(f => fd.append('files', f))
      fd.append('conf', String(conf))
      return fetch(apiBase() + '/api/tree/scan', { method: 'POST', body: fd }).then(j<TreeScanResponse>)
    },
    () => import('./offline/treeScan').then(m => m.scanOnDevice(files, conf, onProgress))),
  /** Canlı kamera karesi: uygulamada her zaman telefonda; gecikme olmasın diye sunucuya gönderilmez. */
  live: async (img: HTMLCanvasElement, size: number, conf: number) => (await import('./offline/detector')).runModel(`agac_yolo11n_${size}`, size, img, img.width, img.height, conf),
  liveReady: async (size: number) => (await import('./offline/detector')).warmup(`agac_yolo11n_${size}`),
  // Bahçe kayıtları bahçede internet olmadan da çalışsın diye her zaman telefonda durur
  ...localOrchards,
  alerts: async (date?: string) => {
    const mine = localAlerts()
    if (getMode() !== 'server') return { date: null, alerts: mine }
    const r = await get<{ date: string | null; alerts: AlertItem[] }>('/api/alerts' + (date ? `?date=${date}` : ''))()
    // aynı bahçe hem telefonda hem sunucudaysa (yedekten yüklenmişse) uyarı bir kez gösterilir
    const have = new Set(mine.map(a => `${a.title}|${a.text}`))
    return { date: r.date, alerts: [...mine, ...r.alerts.filter(a => !have.has(`${a.title}|${a.text}`))] }
  },
  season: () => route(get<Season>('/api/season'), () => json<Season>('season.json')),
  labeling: () => route(get<LabelingResp>('/api/labeling'), () => json<LabelingResp>('labeling.json')),
}

export const CLASS_COLORS: Record<string, string> = {
  halyomorpha_halys: '#e08c00', palomena_prasina: '#3cc83c', nezara_viridula: '#00b4b4', diger_bocek: '#b04cb0', yumurta_kumesi: '#e63c3c',
}
export const RISK_COLORS: Record<string, string> = { 'düşük': '#2e7d32', orta: '#c98a00', 'yüksek': '#c62828', yok: '#2e7d32' }
