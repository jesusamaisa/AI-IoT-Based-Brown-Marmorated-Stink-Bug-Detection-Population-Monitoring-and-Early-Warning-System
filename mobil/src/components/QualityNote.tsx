/** Çekim kalitesi uyarıları; sonuç yine gösterilir. */
export default function QualityNote({ items }: { items: (string | null)[] }) {
  const show = items.filter((x): x is string => !!x)
  if (!show.length) return null
  return <div className="alert orta" role="status" style={{ marginBottom: '.7rem' }}><b>Çekim uyarısı</b>
    {show.map(t => <div key={t}>{t}</div>)}<span className="note">Sayı gerçekte olduğundan düşük çıkabilir.</span></div>
}
