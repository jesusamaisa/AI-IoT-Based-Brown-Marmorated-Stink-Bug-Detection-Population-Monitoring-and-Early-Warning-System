/** Çevrimdışı mücadele asistanı: ana projedeki kokarca.rag ile aynı fikir —
 *  karakter n-gram (3–5) TF-IDF %80 + kök kelime (ilk 5 harf, 1–2 gram) TF-IDF %20, kosinüs benzerliği. */
import type { AskResponse } from '../api'
import { local } from '../platform'

type Chunk = { title: string; heading: string; text: string; source: string }
type Vec = Map<string, number>

const TRMAP: Record<string, string> = { 'İ': 'i', 'I': 'ı' }
const STOP = new Set(['ve', 'ile', 'bir', 'bu', 'da', 'de', 'mi', 'mı', 'mu', 'mü', 'ne', 'için', 'gibi', 'çok', 'daha', 'en',
  'olan', 'olarak', 'var', 'yok', 'ise', 'ki', 'ya', 'veya', 'hem', 'nasıl', 'neden', 'nedir', 'kaç', 'hangi'])
const lower = (s: string) => s.replace(/[İI]/g, c => TRMAP[c]).toLowerCase()

function charGrams(doc: string): string[] {
  const out: string[] = []
  for (const w of lower(doc).split(/\s+/).filter(Boolean)) {
    const p = ` ${w} `
    for (let n = 3; n <= 5; n++) for (let i = 0; i + n <= p.length; i++) out.push(p.slice(i, i + n))
  }
  return out
}
function stemTokens(doc: string): string[] {
  const t = (lower(doc).match(/[a-zçğıöşü]+/g) ?? []).filter(x => !STOP.has(x) && x.length > 1).map(x => x.slice(0, 5))
  const out = [...t]
  for (let i = 0; i + 1 < t.length; i++) out.push(t[i] + ' ' + t[i + 1])
  return out
}

class Tfidf {
  idf = new Map<string, number>()
  docs: Vec[] = []
  private tok: (s: string) => string[]
  constructor(tok: (s: string) => string[], corpus: string[]) {
    this.tok = tok
    const df = new Map<string, number>()
    const tfs = corpus.map(d => { const tf = this.tf(d); tf.forEach((_, k) => df.set(k, (df.get(k) ?? 0) + 1)); return tf })
    const n = corpus.length
    df.forEach((v, k) => this.idf.set(k, Math.log((1 + n) / (1 + v)) + 1))
    this.docs = tfs.map(tf => this.weigh(tf))
  }
  private tf(d: string): Vec { const m: Vec = new Map(); for (const t of this.tok(d)) m.set(t, (m.get(t) ?? 0) + 1); return m }
  private weigh(tf: Vec): Vec {
    const v: Vec = new Map(); let norm = 0
    tf.forEach((c, k) => { const idf = this.idf.get(k); if (idf) { const w = (1 + Math.log(c)) * idf; v.set(k, w); norm += w * w } })
    norm = Math.sqrt(norm) || 1
    v.forEach((w, k) => v.set(k, w / norm))
    return v
  }
  scores(q: string): number[] {
    const qv = this.weigh(this.tf(q))
    return this.docs.map(d => { let s = 0; qv.forEach((w, k) => { s += w * (d.get(k) ?? 0) }); return s })
  }
}

let index: Promise<{ chunks: Chunk[]; vc: Tfidf; vw: Tfidf }> | null = null
function load() {
  index ??= fetch(local('offline/kb.json')).then(r => r.json()).then((chunks: Chunk[]) => {
    const docs = chunks.map(c => `${c.heading}. ${c.heading}. ${c.text}`)
    return { chunks, vc: new Tfidf(charGrams, docs), vw: new Tfidf(stemTokens, docs) }
  })
  return index
}

export async function askOffline(question: string, k = 4): Promise<AskResponse> {
  const { chunks, vc, vw } = await load()
  const sc = vc.scores(question), sw = vw.scores(question)
  const ranked = chunks.map((c, i) => ({ c, s: 0.8 * sc[i] + 0.2 * sw[i] })).filter(x => x.s > 0.02)
    .sort((a, b) => b.s - a.s).slice(0, k)
  if (!ranked.length) {
    return { answer: 'Bilgi tabanında bu soruyla ilgili bir kayıt bulamadım. Lütfen il/ilçe tarım müdürlüğüne danışın.', sources: [], mode: 'retrieval' }
  }
  const sources = ranked.map((x, i) => ({ id: i + 1, title: x.c.title, heading: x.c.heading, text: x.c.text, source: x.c.source, score: +x.s.toFixed(3) }))
  return { answer: `**${ranked[0].c.heading}** [1]\n\n${ranked[0].c.text}`, sources, mode: 'retrieval' }
}
