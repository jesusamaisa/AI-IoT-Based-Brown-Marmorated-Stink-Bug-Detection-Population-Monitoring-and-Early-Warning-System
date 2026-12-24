import { authHeaders } from './lib/account'
import type { Box } from './lib/track'
import type { Season } from './lib/plan'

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

/** Giriş yapıldıysa her isteğe oturum anahtarını ekler; süresi dolduysa hesapsız kullanıma döner. */
async function f(url: string, o: RequestInit = {}): Promise<Response> {
  const h = authHeaders(), r = await fetch(url, { ...o, headers: { ...(o.headers as Record<string, string> | undefined), ...h } })
  if (r.status === 401 && h.Authorization) { localStorage.removeItem('kokarca.hesap'); window.location.href = '/ayarlar' }
  return r
}
const jsonBody = (b: unknown) => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) })

export const api = {
  health: () => f('/api/health').then(j<{ ok: boolean; detector: string | null; classifier: string | null; default_conf?: number }>),
  samples: () => f('/api/samples').then(j<{ id: string; kind: string; condition: string; url: string }[]>),
  detect: (opts: { file?: File; sampleId?: string; conf?: number; sahi: boolean; classify: boolean; cam: boolean }) => {
    const fd = new FormData()
    if (opts.file) fd.append('file', opts.file)
    if (opts.sampleId) fd.append('sample_id', opts.sampleId)
    if (opts.conf !== undefined) fd.append('conf', String(opts.conf))
    fd.append('sahi', String(opts.sahi))
    fd.append('classify', String(opts.classify))
    fd.append('cam', String(opts.cam))
    return f('/api/detect', { method: 'POST', body: fd }).then(j<DetectResponse>)
  },
  traps: (date?: string) => f('/api/traps' + (date ? `?date=${date}` : '')).then(j<{ date: string; dates: string[]; traps: Trap[] }>),
  series: (id: string) => f(`/api/traps/${id}/series`).then(j<{ trap_id: string; series: SeriesPoint[]; frames: Record<string, number | string>[] }>),
  gbif: () => f('/api/gbif').then(j<{ species: string; country: string; lat: number; lon: number; date: string; locality: string }[]>),
  fuzzy: (new7: number, generation: number, tmean7: number) =>
    f(`/api/fuzzy?new7=${new7}&generation=${generation}&tmean7=${tmean7}`).then(j<{ risk: number; label: string }>),
  ask: (question: string, context?: string) =>
    f('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, context }) }).then(j<AskResponse>),
  reports: () => f('/api/reports').then(j<{ id: number; created: string; lat: number; lon: number; species: string; count: number; note: string }[]>),
  addReport: (r: { lat: number; lon: number; species: string; count: number; note: string }) =>
    f('/api/reports', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(r) }).then(j<{ ok: boolean }>),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  results: () => f('/api/results').then(j<any>),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  region: () => f('/api/region').then(j<any>),
  treeInfo: () => f('/api/tree/info').then(j<TreeInfo>),
  treeScan: (files: File[], conf: number) => {
    const fd = new FormData()
    files.forEach(f => fd.append('files', f))
    fd.append('conf', String(conf))
    return f('/api/tree/scan', { method: 'POST', body: fd }).then(j<TreeScanResponse>)
  },
  orchards: () => f('/api/orchards').then(j<OrchardRow[]>),
  addOrchard: (o: OrchardIn) => f('/api/orchards', jsonBody(o)).then(j<{ id: number }>),
  orchard: (id: number) => f(`/api/orchards/${id}`).then(j<{ orchard: OrchardRow; scans: ScanRow[] }>),
  addScan: (id: number, s: ScanIn) => f(`/api/orchards/${id}/scans`, jsonBody(s)).then(j<{ id: number }>),
  delScan: (id: number, sid: number) => f(`/api/orchards/${id}/scans/${sid}`, { method: 'DELETE' }).then(j<{ ok: boolean }>),
  delOrchard: (id: number) => f(`/api/orchards/${id}`, { method: 'DELETE' }).then(j<{ ok: boolean }>),
  events: (id: number) => f(`/api/orchards/${id}/events`).then(j<EventRow[]>),
  addEvent: (id: number, e: EventIn) => f(`/api/orchards/${id}/events`, jsonBody(e)).then(j<{ id: number }>),
  delEvent: (id: number, eid: number) => f(`/api/orchards/${id}/events/${eid}`, { method: 'DELETE' }).then(j<{ ok: boolean }>),
  backup: () => f('/api/backup').then(j<Backup>),
  restore: (b: Backup) => f('/api/restore', jsonBody(b)).then(j<Restored>),
  season: () => f('/api/season').then(j<Season>),
  alerts: (date?: string) => f('/api/alerts' + (date ? `?date=${date}` : '')).then(j<{ date: string | null; alerts: AlertItem[] }>),
  /** Canlı kamera karesi: sunucuda işlenir, saklanmaz. Kutular görüntünün pikselinde döner. */
  live: async (img: HTMLCanvasElement, size: number, conf: number): Promise<Box[]> => {
    const k = Math.min(1, size / Math.max(img.width, img.height)), c = document.createElement('canvas'), fd = new FormData()
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k)
    const g = c.getContext('2d')!; g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, c.width, c.height)
    fd.append('file', await new Promise<Blob>((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('kare hazırlanamadı')), 'image/jpeg', 0.92)), 'kare.jpg')
    fd.append('size', String(size)); fd.append('conf', String(conf))
    const r = await f('/api/live', { method: 'POST', body: fd }).then(j<{ boxes: number[][] }>)
    return r.boxes.map(([x1, y1, x2, y2, c, s]) => ({ x1: x1 * img.width, y1: y1 * img.height, x2: x2 * img.width, y2: y2 * img.height, c, s }))
  },
  liveReady: async (_size: number) => {},
  labeling: () => f('/api/labeling').then(j<{ manual: number; total: number; by_kind: Record<string, { done: number; total: number }> }>),
}

export const CLASS_COLORS: Record<string, string> = {
  halyomorpha_halys: '#e08c00', palomena_prasina: '#3cc83c', nezara_viridula: '#00b4b4', diger_bocek: '#b04cb0', yumurta_kumesi: '#e63c3c',
}
export const RISK_COLORS: Record<string, string> = { 'düşük': '#2e7d32', orta: '#c98a00', 'yüksek': '#c62828', yok: '#2e7d32' }
