import { useEffect, useState } from 'react'
import { api } from '../api'
import { isNative } from '../platform'

const KIND: Record<string, string> = { trap: 'Tuzak kareleri', closeup: 'Yakın çekimler', web: 'İnternet görselleri' }

export default function Labeling() {
  const [s, setS] = useState<{ manual: number; total: number; by_kind: Record<string, { done: number; total: number }> } | null>(null)
  useEffect(() => { api.labeling().then(setS) }, [])
  return (
    <>
      <h1>Etiketleme durumu</h1>
      <p className="lead">Modelin gerçek başarısını ölçmek ve artırmak için ön-etiketlerin elle düzeltilmesi gerekir. Görseller Label Studio'ya
        ön-etiketli (kutular hazır) yüklenir, siz yalnızca hatalı kutuları düzeltirsiniz.</p>
      {isNative && <div className="offline-note" style={{ marginBottom: '1rem' }}>Etiketleme Label Studio ile bilgisayarda yapılır.
        Bu sayfa telefonda yalnızca ilerlemeyi ve adımları gösterir.</div>}
      <div className="grid g4" style={{ marginBottom: '1rem' }}>
        <div className="card stat"><span className="v">{s?.manual ?? '…'}</span><span className="l">elle etiketli görsel</span></div>
        {s && Object.entries(s.by_kind).map(([k, v]) => (
          <div className="card stat" key={k}><span className="v">{v.done}/{v.total}</span><span className="l">{KIND[k] ?? k}</span>
            <div style={{ height: 6, background: '#eee', borderRadius: 3, marginTop: 4 }}><div style={{ width: `${(100 * v.done) / v.total}%`, height: 6, background: 'var(--brand)', borderRadius: 3 }} /></div>
          </div>))}
      </div>
      <div className="card">
        <h2>Adımlar</h2>
        <ol style={{ paddingLeft: '1.2rem' }}>
          <li><code>tools\label_studio.ps1</code> dosyasını çalıştırın. Label Studio <code>http://localhost:8080</code> adresinde açılır.</li>
          <li>Hesap oluşturun, yeni proje açın, <i>Labeling Setup → Code</i> bölümüne <code>data\labelstudio\label_config.xml</code> içeriğini yapıştırın.</li>
          <li><i>Settings → Cloud Storage → Add Source Storage → Local files</i>: yol olarak <code>…\kokarca-tespit\data\images</code> girin, <b>Treat every bucket object as a source file</b> seçeneğini kapatın, kaydedin (Sync yapmayın).</li>
          <li><i>Import</i> ile önce <code>data\labelstudio\tasks_batch1.json</code> dosyasını yükleyin (290 görev: çeşitliliğe göre seçilmiş 120 tuzak karesi, 100 yakın çekim, 70 internet görseli).</li>
          <li>Kutuları düzeltin: kısayollar <b>1</b> kahverengi, <b>2</b> yeşil, <b>3</b> Nezara, <b>4</b> diğer böcek.</li>
          <li><i>Export → JSON</i> ile dışa aktarın ve: <code>python -m kokarca.labelstudio import indirilen.json</code></li>
          <li><code>tools\retrain.ps1</code> veri setini yeniden kurar, modelleri eğitir ve tüm raporu günceller.</li>
        </ol>
        <p className="note">Roboflow tercih ederseniz <code>python -m kokarca.labelstudio roboflow</code> ön-etiketli YOLO paketini üretir. Roboflow'dan YOLO formatında
          dışa aktarıp <code>python -m kokarca.labelstudio import-yolo klasör</code> ile geri alabilirsiniz.</p>
      </div>
    </>
  )
}
