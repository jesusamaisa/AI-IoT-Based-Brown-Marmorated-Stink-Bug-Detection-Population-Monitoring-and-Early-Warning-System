/** Bahçe kayıtlarını Excel'de açılan CSV yapar (Türkçe Excel: noktalı virgül + UTF-8 imi). */
import type { EventRow, OrchardRow, ScanRow } from '../api'

const cell = (v: unknown) => {
  let s = v === null || v === undefined ? '' : String(v)
  if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s)) s = `'${s}` // not alanı formül olarak çalışmasın
  return /[";\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}
const tr = (iso: string) => { const [d, t] = iso.split('T'), [y, m, g] = d.split('-'); return [`${g}.${m}.${y}`, t?.slice(0, 5) ?? ''] }

export function orchardCsv(o: OrchardRow, scans: ScanRow[], events: EventRow[]): string {
  const head = ['Kayıt', 'Tarih', 'Saat', 'Bahçe', 'Sıra', 'Ağaç', 'Kahverengi kokarca', 'Yeşil kokarca', 'Diğer böcek', 'Yumurta/yavru kümesi', 'Tuzakta yeni kokarca', 'Kaynak', 'Not']
  const rows = [
    ...scans.map(s => ({ k: s.created, v: ['tarama', ...tr(s.created), o.name, s.row + 1, s.col + 1, s.halys, s.green, s.other, s.eggs, '', s.source, s.note] })),
    ...events.map(e => ({ k: e.date, v: [e.kind === 'tuzak' ? 'tuzak kontrolü' : e.kind, ...tr(e.date), o.name, e.row === null ? '' : e.row + 1, e.col === null ? '' : e.col + 1, '', '', '', '', e.count, 'günlük', e.note] })),
  ].sort((a, b) => a.k.localeCompare(b.k))
  return '\ufeff' + [head, ...rows.map(r => r.v)].map(r => r.map(cell).join(';')).join('\r\n') + '\r\n'
}

export const fileName = (name: string, ext: string) => {
  const map: Record<string, string> = { ç: 'c', ğ: 'g', ı: 'i', ö: 'o', ş: 's', ü: 'u' }
  const s = name.toLocaleLowerCase('tr').replace(/[çğıöşü]/g, c => map[c]).replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '') || 'bahce'
  const d = new Date()
  return `${s}_${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}.${ext}`
}
