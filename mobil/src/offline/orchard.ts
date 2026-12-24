/** Bahçe ve ağaç kayıtları: telefonda (localStorage) saklanır, internet gerektirmez. */
import type { AlertItem, Backup, EventIn, EventRow, OrchardIn, OrchardRow, Restored, ScanIn, ScanRow } from '../api'

type Store = { next: number; orchards: Omit<OrchardRow, 'n_scans' | 'last_scan'>[]; scans: ScanRow[]; events: EventRow[]; marks?: Marks }
/** Silinen ve geri getirilen kayıtların anahtarları (backend/orchard.py ile aynı); aynı anahtarda en son işaret geçerlidir. */
export type Marks = Record<string, { when: string; gone: boolean }>
export const CHANGED = 'kokarca-degisti'
const KEY = 'kokarca.bahce'
const load = (): Store => { const empty: Store = { next: 1, orchards: [], scans: [], events: [] }; try { return { ...empty, ...JSON.parse(localStorage.getItem(KEY) ?? '') as Store } } catch { return empty } }
const write = (s: Store) => localStorage.setItem(KEY, JSON.stringify(s))
const save = (s: Store) => { write(s); window.dispatchEvent(new Event(CHANGED)) }
const now = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19) }
const stamp = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 23) }
type Head = { name: string; created: string }
const txt = (v: unknown) => v === null || v === undefined ? '' : String(v)
const kOrchard = (o: Head) => `o|${o.name}|${o.created.slice(0, 19)}`
const kScan = (o: Head, x: ScanIn & { created: string }) => ['s', o.name, o.created.slice(0, 19), x.row, x.col, x.created.slice(0, 19), x.halys, x.green, x.other, x.eggs, x.source, x.note].map(txt).join('|')
const kEvent = (o: Head, x: EventIn) => ['e', o.name, o.created.slice(0, 19), x.date, x.kind, x.row, x.col, x.count, x.note].map(txt).join('|')
const mark = (s: Store, key: string, gone: boolean) => { (s.marks ??= {})[key] = { when: stamp(), gone } }
const info = (s: Store, o: Store['orchards'][number]): OrchardRow => {
  const m = s.scans.filter(x => x.orchard_id === o.id)
  return { ...o, n_scans: m.length, last_scan: m.at(-1)?.created ?? null }
}

export const localOrchards = {
  orchards: async () => { const s = load(); return s.orchards.map(o => info(s, o)) },
  addOrchard: async (o: OrchardIn) => {
    const s = load(), id = s.next++
    s.orchards.push({ id, created: now(), name: o.name.trim(), rows: o.rows, cols: o.cols, lat: null, lon: null }); save(s)
    return { id }
  },
  orchard: async (id: number) => {
    const s = load(), o = s.orchards.find(x => x.id === id)
    if (!o) throw new Error('bahçe bulunamadı')
    return { orchard: info(s, o), scans: s.scans.filter(x => x.orchard_id === id) }
  },
  addScan: async (oid: number, x: ScanIn) => {
    const s = load(), o = s.orchards.find(q => q.id === oid)
    if (!o) throw new Error('bahçe bulunamadı')
    if (x.row < 0 || x.col < 0 || x.row >= o.rows || x.col >= o.cols) throw new Error('ağaç bahçe sınırları dışında')
    const id = s.next++
    s.scans.push({ ...x, id, orchard_id: oid, created: now() }); save(s)
    return { id }
  },
  delScan: async (oid: number, sid: number) => {
    const s = load(), o = s.orchards.find(q => q.id === oid), x = s.scans.find(q => q.id === sid && q.orchard_id === oid)
    if (o && x) { mark(s, kScan(o, x), true); s.scans = s.scans.filter(q => q !== x); save(s) }
    return { ok: true }
  },
  delOrchard: async (id: number) => {
    const s = load(), o = s.orchards.find(q => q.id === id)
    if (o) mark(s, kOrchard(o), true)
    save({ ...s, orchards: s.orchards.filter(o => o.id !== id), scans: s.scans.filter(x => x.orchard_id !== id), events: s.events.filter(x => x.orchard_id !== id) })
    return { ok: true }
  },
  events: async (id: number) => load().events.filter(e => e.orchard_id === id).sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id),
  addEvent: async (oid: number, e: EventIn) => {
    const s = load(), o = s.orchards.find(q => q.id === oid)
    if (!o) throw new Error('bahçe bulunamadı')
    checkEvent(o, e)
    const id = s.next++
    s.events.push({ ...clean(e), id, orchard_id: oid }); save(s)
    return { id }
  },
  delEvent: async (oid: number, eid: number) => {
    const s = load(), o = s.orchards.find(q => q.id === oid), x = s.events.find(q => q.id === eid && q.orchard_id === oid)
    if (o && x) { mark(s, kEvent(o, x), true); s.events = s.events.filter(q => q !== x); save(s) }
    return { ok: true }
  },
  backup: async (): Promise<Backup> => {
    const s = load()
    return { app: 'kokarca', version: 1, created: now(), orchards: s.orchards.map(o => ({ name: o.name, created: o.created, rows: o.rows, cols: o.cols, lat: o.lat, lon: o.lon,
      scans: s.scans.filter(x => x.orchard_id === o.id).map(({ id: _i, orchard_id: _o, ...x }) => x),
      events: s.events.filter(x => x.orchard_id === o.id).map(({ id: _i, orchard_id: _o, ...x }) => x) })) }
  },
  /** Yedeği var olan kayıtlara ekler, silmez; aynı yedek ikinci kez yüklenirse çoğalmaz (backend/orchard.py ile aynı kural). */
  restore: async (b: Backup): Promise<Restored> => {
    const s = load(), n: Restored = { orchards: 0, scans: 0, events: 0 }, bad = () => { throw new Error('Yedek dosyası bozuk: içindeki kayıtlardan biri geçersiz.') }
    const int = (v: unknown, lo: number, hi: number) => Number.isInteger(v) && (v as number) >= lo && (v as number) <= hi
    const iso = (v: unknown) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(v) && !Number.isNaN(Date.parse(v))
    for (const o of b.orchards) { // önce hepsi denetlenir, sonra yazılır: yarım yükleme kalmaz
      if (typeof o?.name !== 'string' || !o.name.trim() || o.name.length > 80 || !int(o.rows, 1, 60) || !int(o.cols, 1, 60) || !iso(o.created) || !Array.isArray(o.scans ?? []) || !Array.isArray(o.events ?? [])) bad()
      for (const x of o.scans ?? []) if (!int(x.row, 0, o.rows - 1) || !int(x.col, 0, o.cols - 1) || ![x.halys, x.green, x.other, x.eggs].every(v => int(v, 0, 10000)) || !iso(x.created)) bad()
      for (const x of o.events ?? []) { if (typeof x.date !== 'string' || !KINDS.includes(x.kind) || (x.count !== null && !int(x.count, 0, 10000))) bad(); checkEvent(o, x) }
    }
    const keys = put(s, b, n)
    for (const k of keys) if (s.marks?.[k]?.gone) mark(s, k, false)
    save(s)
    return n
  },
}

const sKey = (x: ScanIn & { created: string }) => JSON.stringify([x.row, x.col, x.created, x.halys, x.green, x.other, x.eggs, x.source, x.note])
const eKey = (x: EventIn) => JSON.stringify([x.date, x.kind, x.row, x.col, x.count, x.note])
/** Yedekteki eksik kayıtları s içine ekler; dönen liste yedekteki bütün anahtarlardır. */
function put(s: Store, b: Backup, n: Restored, gone: (k: string) => boolean = () => false): string[] {
  const keys: string[] = []
  for (const o of b.orchards) {
    const head = { name: o.name.trim(), created: o.created }
    keys.push(kOrchard(head))
    if (gone(kOrchard(head))) continue
    let q = s.orchards.find(x => x.name === head.name && x.created === o.created)
    if (!q) { q = { id: s.next++, created: o.created, name: head.name, rows: o.rows, cols: o.cols, lat: o.lat ?? null, lon: o.lon ?? null }; s.orchards.push(q); n.orchards++ }
    const oid = q.id, hs = new Set(s.scans.filter(x => x.orchard_id === oid).map(sKey)), he = new Set(s.events.filter(x => x.orchard_id === oid).map(eKey))
    for (const x of o.scans ?? []) {
      const v = { row: x.row, col: x.col, created: x.created, halys: x.halys, green: x.green, other: x.other, eggs: x.eggs, source: String(x.source ?? '').slice(0, 20), note: String(x.note ?? '').slice(0, 300) }
      keys.push(kScan(head, v))
      if (!hs.has(sKey(v)) && !gone(kScan(head, v))) { hs.add(sKey(v)); s.scans.push({ ...v, id: s.next++, orchard_id: oid }); n.scans++ }
    }
    for (const x of o.events ?? []) { const v = clean(x); keys.push(kEvent(head, v)); if (!he.has(eKey(v)) && !gone(kEvent(head, v))) { he.add(eKey(v)); s.events.push({ ...v, id: s.next++, orchard_id: oid }); n.events++ } }
  }
  s.scans.sort((x, y) => x.created.localeCompare(y.created) || x.id - y.id) // uyarılar ve harita son kaydı sıradan okur
  return keys
}
/** Sunucuya gönderilecek kayıtlar ve silme işaretleri */
export const exportSync = async () => ({ backup: await localOrchards.backup(), marks: load().marks ?? {} })
/** Sunucudan gelen birleşmiş kayıtları telefona işler; eklenen kayıt sayısını döndürür. */
export function applySync(b: Backup, marks: Marks): number {
  const s = load(), m = { ...s.marks }, n: Restored = { orchards: 0, scans: 0, events: 0 }
  for (const [k, v] of Object.entries(marks)) if (!m[k] || v.when > m[k].when) m[k] = v
  s.marks = m
  const gone = (k: string) => !!m[k]?.gone, head = new Map(s.orchards.map(o => [o.id, o]))
  s.scans = s.scans.filter(x => !gone(kScan(head.get(x.orchard_id)!, x))); s.events = s.events.filter(x => !gone(kEvent(head.get(x.orchard_id)!, x)))
  s.orchards = s.orchards.filter(o => !gone(kOrchard(o)))
  const left = new Set(s.orchards.map(o => o.id)); s.scans = s.scans.filter(x => left.has(x.orchard_id)); s.events = s.events.filter(x => left.has(x.orchard_id))
  put(s, b, n, gone); write(s)
  return n.orchards + n.scans + n.events
}

const KINDS = ['tuzak', 'mücadele', 'gözlem']
const clean = (e: EventIn): EventIn => ({ date: e.date, kind: e.kind, row: e.row ?? null, col: e.col ?? null, count: e.kind === 'tuzak' ? e.count : null, note: String(e.note ?? '').trim().slice(0, 300) })
function checkEvent(o: { rows: number; cols: number }, e: EventIn) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(e.date) || Number.isNaN(Date.parse(e.date))) throw new Error('tarih geçersiz')
  if ((e.row === null) !== (e.col === null)) throw new Error('ağaç için sıra ve ağaç numarası birlikte verilmeli')
  if (e.row !== null && e.col !== null && (e.row < 0 || e.col < 0 || e.row >= o.rows || e.col >= o.cols)) throw new Error('ağaç bahçe sınırları dışında')
  if (e.kind === 'tuzak' && e.count === null) throw new Error('tuzak kontrolünde böcek sayısı gerekli')
}

/** Son taramada kahverengi kokarcası artan ağaçlar (backend/orchard.py ile aynı kural). */
export function localAlerts(): AlertItem[] {
  const s = load(), m = new Map<string, ScanRow[]>()
  for (const x of s.scans) { const k = `${x.orchard_id}-${x.row}-${x.col}`; m.set(k, [...(m.get(k) ?? []), x]) }
  const out: AlertItem[] = []
  for (const v of m.values()) {
    const [a, b] = [v.at(-2), v.at(-1)]
    if (a && b && b.halys > a.halys) out.push({ key: `yerel-${b.id}`, kind: 'ağaç', level: 'orta', simulated: false,
      title: `${s.orchards.find(o => o.id === b.orchard_id)?.name ?? 'Bahçe'}, sıra ${b.row + 1} ağaç ${b.col + 1}: ${a.halys} → ${b.halys} kokarca`,
      text: 'Son taramada kahverengi kokarca sayısı bir önceki taramaya göre arttı.' })
  }
  return out
}
