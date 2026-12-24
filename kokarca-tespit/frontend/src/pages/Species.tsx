import { useState } from 'react'
import { Link } from 'react-router-dom'
import Bug from '../components/Bug'
import NutDamage from '../components/NutDamage'
import { GROUPS, SOURCES, SPECIES, type Species as Sp } from '../speciesData'

const MONTHS = ['Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas']
// [başlangıç ayı indeksi (Mar=0), bitiş (dahil), etiket, renk]
const TIMELINE: { name: string; bars: [number, number, string, string][] }[] = [
  { name: 'Fındık', bars: [[2, 3, 'meyve tutumu, kabuk sertleşir', '#a5d6a7'], [4, 5, 'iç dolumu', '#66bb6a'], [5, 6, 'hasat', '#c9a227']] },
  { name: 'Kahverengi kokarca', bars: [[1, 2, 'kışlaktan çıkış', '#e0b48a'], [3, 5, 'fındıkta beslenme', '#c0392b'], [6, 7, 'evlere kümelenme', '#8d6e63']] },
  { name: 'Yeşil kokarca', bars: [[2, 5, 'fındıkta beslenme', '#2e7d32']] },
  { name: 'Samuray arısı', bars: [[3, 5, 'yumurta parazitlemesi', '#34495e']] },
]

function Meter({ level, color }: { level: number; color: string }) {
  return (
    <div className="meter" title={`Fındığa zarar gücü: ${level}/5`}>
      {[1, 2, 3, 4, 5].map(i => <span key={i} className={i <= level ? 'on' : ''} style={{ animationDelay: `${i * 0.12}s`, ...(i <= level ? { background: color } : {}) }} />)}
    </div>
  )
}

function Stat({ s, color, i }: { s: NonNullable<Sp['stats']>[number]; color: string; i: number }) {
  return (
    <div className="statbar">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <span>{s.label}</span><b>{s.unit === '%' ? '%' : ''}{s.value.toLocaleString('tr-TR')}</b>
      </div>
      <div className="track"><div className="fill" style={{ width: `${(100 * s.value) / s.max}%`, background: color, animationDelay: `${i * 0.15}s` }} /></div>
      <div className="note">{s.src}</div>
    </div>
  )
}

export default function Species() {
  const [filter, setFilter] = useState<'hepsi' | keyof typeof GROUPS>('hepsi')
  const [sel, setSel] = useState(SPECIES[0].id)
  const sp = SPECIES.find(s => s.id === sel)!
  const list = SPECIES.filter(s => filter === 'hepsi' || s.group === filter)
  const halys = SPECIES[0], prasina = SPECIES[1], green = SPECIES[3], wasp = SPECIES[5]

  return (
    <>
      <h1>Türler ve fındığa zararları</h1>
      <p className="lead">Fındık bahçesinde ve tuzakta karşılaşılan kokarcalar, onlara benzeyen zararsız türler ve faydalı böcekler.
        Her türün nasıl tanındığını, fındığa ne zaman ve ne kadar zarar verdiğini görün.</p>

      {/* dalda yürüyen böcekler */}
      <div className="branch card">
        <svg className="branchsvg" viewBox="0 0 1200 120" preserveAspectRatio="none">
          <path d="M0 78 C 200 64, 380 92, 600 76 S 1000 66, 1200 80" stroke="#7a4e25" strokeWidth="10" fill="none" strokeLinecap="round" />
          {[150, 430, 720, 990].map((x, i) => (
            <g key={x} transform={`translate(${x} ${i % 2 ? 70 : 82})`}>
              <ellipse cx="0" cy={i % 2 ? -26 : 26} rx="34" ry="13" fill="#79a94a" transform={`rotate(${i % 2 ? -24 : 22})`} />
              <circle cx="22" cy={i % 2 ? 20 : -18} r="11" fill="#b5793d" stroke="#7a4e25" strokeWidth="2" />
              <path d={`M14 ${i % 2 ? 12 : -10} q8 -6 16 0`} stroke="#79a94a" strokeWidth="5" fill="none" />
            </g>))}
        </svg>
        <div className="walker w1"><div className="face-right"><Bug spec={halys.spec} size={46} walk={0.35} /></div></div>
        <div className="walker w2"><div className="face-right"><Bug spec={prasina.spec} size={40} walk={0.4} /></div></div>
        <div className="walker w3"><div className="face-right"><Bug spec={green.spec} size={38} walk={0.38} /></div></div>
        <div className="flyer"><Bug spec={wasp.spec} size={30} /></div>
      </div>

      <div className="chips" style={{ margin: '1rem 0 .8rem' }}>
        <button className={filter === 'hepsi' ? 'on' : ''} onClick={() => setFilter('hepsi')}>Hepsi ({SPECIES.length})</button>
        {Object.entries(GROUPS).map(([k, v]) => (
          <button key={k} className={filter === k ? 'on' : ''} onClick={() => setFilter(k as keyof typeof GROUPS)}>
            {v} ({SPECIES.filter(s => s.group === k).length})</button>))}
      </div>

      <div className="spgrid">
        {list.map(s => (
          <button key={s.id} className={`spcard ${s.id === sel ? 'sel' : ''}`} onClick={() => { setSel(s.id); document.getElementById('detay')?.scrollIntoView({ behavior: 'smooth' }) }}>
            <div className="spbug"><Bug spec={s.spec} size={92} walk={s.walk} title={s.tr} /></div>
            <div className="sptext">
              <span className={`tag g-${s.group}`}>{s.status}</span>
              <b>{s.tr}</b>
              <i>{s.latin}</i>
              <div className="row" style={{ gap: '.4rem' }}>
                <span className="note">Fındığa zarar</span>
                {s.group === 'faydali' ? <span className="tag g-faydali">yok · faydalı</span> : <Meter level={s.level} color={s.color} />}
              </div>
            </div>
          </button>))}
      </div>

      <div className="split" id="detay" style={{ marginTop: '1rem' }}>
        <div className="card spdetail" key={sp.id}>
          <div className="row" style={{ alignItems: 'flex-start', gap: '1.2rem', flexWrap: 'nowrap' }}>
            <div className="bigbug"><Bug spec={sp.spec} size={170} walk={sp.walk * 1.2} title={sp.tr} /></div>
            <div style={{ flex: 1 }}>
              <span className={`tag g-${sp.group}`}>{sp.status}</span>
              <h2 style={{ margin: '.3rem 0 0', fontSize: '1.5rem' }}>{sp.tr}</h2>
              <div className="muted"><i>{sp.latin}</i> · {sp.size}</div>
              {sp.group !== 'faydali' && <div className="row" style={{ marginTop: '.4rem' }}><span className="note">Fındığa zarar gücü</span><Meter level={sp.level} color={sp.color} /></div>}
              <h3 style={{ marginTop: '.9rem' }}>Nasıl tanınır?</h3>
              <ul className="tips">{sp.id_tips.map(t => <li key={t}>{t}</li>)}</ul>
            </div>
          </div>
          <h3>Fındığa etkisi</h3>
          <p style={{ marginTop: 0 }}>{sp.damage}</p>
          <div className="grid g2">
            <div><h3>Ne zaman?</h3><p style={{ marginTop: 0 }}>{sp.season}</p></div>
            <div><h3>Ne yapmalı?</h3><p style={{ marginTop: 0 }}>{sp.todo}</p></div>
          </div>
          {sp.facts && <p className="note">{sp.facts.join(' ')}</p>}
        </div>
        <div className="card" key={sp.id + 's'}>
          <h2>Rakamlarla</h2>
          {sp.stats ? sp.stats.map((s, i) => <Stat key={s.label} s={s} color={sp.color} i={i} />)
            : <p className="muted">Bu tür için Türkiye fındık bahçelerinde ayrı bir sayısal zarar verisi bulunamadı. Değerlendirme nitel.</p>}
          <div className="row" style={{ marginTop: '1rem' }}>
            <Link className="btn" to="/tespit">Fotoğraftan türü tanı →</Link>
            <Link className="btn ghost" to="/asistan" state={{ context: `Kullanıcı ${sp.tr} (${sp.latin}) türünü inceliyor.` }}>Asistana sor</Link>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: '1rem' }}>
        <h2>Kokarca fındığa nasıl zarar verir?</h2>
        <p className="muted" style={{ marginTop: 0 }}>Kokarca hortumunu (stilet) kabuktan içeri sokar, tükürük enzimleriyle iç dokuyu sindirip emer.
          Oluşan zararın biçimi, beslenmenin fındığın hangi gelişim döneminde olduğuna bağlıdır.</p>
        <NutDamage bug={sp.group === 'zararli' ? sp.spec : halys.spec} />
      </div>

      <div className="grid g2" style={{ marginTop: '1rem' }}>
        <div className="card">
          <h2>Türlere göre fındığa zarar gücü</h2>
          {SPECIES.filter(s => s.group !== 'faydali').map(s => (
            <div key={s.id} className="cmp" onClick={() => setSel(s.id)}>
              <div className="cmpbug"><Bug spec={s.spec} size={30} walk={0} /></div>
              <span style={{ width: 170 }}>{s.tr}</span>
              <div className="track" style={{ flex: 1 }}><div className="fill" style={{ width: `${s.level * 20}%`, background: s.color }} /></div>
              <b style={{ width: 34, textAlign: 'right' }}>{s.level}/5</b>
            </div>))}
          <p className="note">Nitel değerlendirme: yaygınlık, yoğunluk ve iç fındıkta oluşturduğu zarara dair literatüre göre. Faydalı türler fındığa zarar vermez.</p>
        </div>
        <div className="card">
          <h2>Sezon takvimi</h2>
          <div className="tl">
            <div className="tlrow head"><span />{MONTHS.map(m => <span key={m}>{m}</span>)}</div>
            {TIMELINE.map(r => (
              <div key={r.name} className="tlrow">
                <span className="tlname">{r.name}</span>
                <div className="tlbars">
                  {r.bars.map(([a, b, l, c], i) => (
                    <div key={i} className="tlbar" title={l} style={{ left: `${(a / MONTHS.length) * 100}%`, width: `${((b - a + 1) / MONTHS.length) * 100}%`, background: c, animationDelay: `${i * 0.2}s` }}>{l}</div>))}
                </div>
              </div>))}
          </div>
          <p className="note">Kahverengi kokarcanın fındıkta beslendiği dönem, iç dolumuyla çakışır. Batı Karadeniz'de (Düzce, Sakarya) 1. kuşak Ordu'dan yaklaşık bir hafta erken çıkar.</p>
        </div>
      </div>

      <div className="card note" style={{ marginTop: '1rem' }}>
        <b>Kaynaklar:</b>
        <ul style={{ margin: '.3rem 0 0', paddingLeft: '1.1rem' }}>
          {SOURCES.map(s => <li key={s.u}><a href={s.u} target="_blank" rel="noreferrer">{s.t}</a></li>)}
        </ul>
        Böcek çizimleri bu proje için hazırlanmış stilize çizimlerdir; ölçekli değildir.
      </div>
    </>
  )
}
