/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useState } from 'react'
import { api, figureUrl } from '../api'

const n = (v: any, d = 3) => (v === null || v === undefined || Number.isNaN(v) ? '—' : Number(v).toFixed(d))
const pct = (v: any) => (v === null || v === undefined ? '—' : `${(Number(v) * 100).toFixed(1)}%`)
const NAME: Record<string, string> = {
  yolo11s_all: 'YOLO11s', yolo11n_all: 'YOLO11n', yolov8s_all: 'YOLOv8s', yolov8n_all: 'YOLOv8n', rtdetr_l_all: 'RT-DETR-L',
  yolo11s_day: 'YOLO11s (gündüz)', yolo11s_night: 'YOLO11s (gece)', tuzak2_yolo11s: 'Yeni tuzak modeli (YOLO11s)',
}
const FIG_TITLES: Record<string, string> = {
  'model_comparison.png': 'Model karşılaştırması', 'count_scatter.png': 'Sayım uyumu', 'daynight_matrix.png': 'Gece/gündüz çapraz başarı',
  'classifier_confusion.png': 'Tür sınıflandırıcı', 'risk_timeseries.png': 'Tuzak, gün-derece ve risk', 'fuzzy_membership.png': 'Bulanık üyelik fonksiyonları',
  'dataset_overview.png': 'Veri seti', 'prelabel_examples.jpg': 'Klasik CV ön-etiketleri', 'test_predictions.jpg': 'Test tahminleri',
  'eigencam.jpg': 'EigenCAM ısı haritaları',
}

export default function Results() {
  const [r, setR] = useState<any>(null)
  useEffect(() => { api.results().then(setR) }, [])
  if (!r) return <p><span className="spinner" /> Yükleniyor…</p>
  const det = (r.detection as any[]).filter(x => x.test === 'test_all')
  const best = r.best_model
  return (
    <>
      <h1>Model sonuçları</h1>
      {r.retrain?.models?.tuzak2_yolo11s && (() => {
        const o = r.retrain.models.yolo11s_all, y = r.retrain.models.tuzak2_yolo11s
        const rows: [string, any, number][] = [['Eski model, eski eşik', o.test_025, 0.25], ['Eski model, seçilen eşik', o.test, o.threshold], ['Yeni model, seçilen eşik', y.test, y.threshold]]
        return <div className="card" style={{ marginBottom: '1rem' }}>
          <h2>Yeniden eğitilen tuzak modeli</h2>
          <p className="note">Eğitim etiketleri düzeltilip model yeniden eğitildi. Aynı {r.retrain.test_frames} test karesinde sayım hatası kare başına {n(o.test_025.all.count_mae, 1)} böcekten {n(y.test.all.count_mae, 1)} böceğe indi.
            Eşikler ayrı {r.retrain.val_frames} doğrulama karesinde seçildi. Etiketleri yapay zekâ düzeltti, uzman onayı yoktur; kareler tek tuzaktan geldiği için başka tuzaklarda hata daha yüksek olabilir.</p>
          <table className="t"><thead><tr><th>Model</th><th>Eşik</th><th>AP@0.3</th><th>Kesinlik</th><th>Duyarlılık</th><th>Gerçek / kare</th><th>Sayılan / kare</th><th>Sayım MAE</th><th>MAE gündüz</th><th>MAE gece</th></tr></thead>
            <tbody>{rows.map(([ad, t, e], i) => (
              <tr key={ad} className={i === 2 ? 'best' : ''}><td>{ad}</td><td>{n(e, 2)}</td><td>{n(t.all.AP)}</td><td>{n(t.all.precision)}</td><td>{n(t.all.recall)}</td>
                <td>{n(t.all.true_per_frame, 1)}</td><td>{n(t.all.counted_per_frame, 1)}</td><td>{n(t.all.count_mae, 2)}</td><td>{n(t.day.count_mae, 2)}</td><td>{n(t.night.count_mae, 2)}</td></tr>))}</tbody></table>
        </div>
      })()}

      <div className="alert" style={{ marginBottom: '1rem' }}>
        <b>Önemli:</b> Bu uyarının altındaki ilk tablo <b>otomatik ön-etiketlerle</b> ölçüldü. Oradaki doğruluk değerleri modelin bu
        etiketlerle uyumudur, gerçek başarı değildir. Düzeltilmiş etiketlerle yapılan ölçümler yukarıdaki yeni model tablosunda ve ilk modellerin ikinci tablosundadır.
      </div>

      <div className="card" style={{ marginBottom: '1rem' }}>
        <h2>Tespit modelleri (test kümesi, zaman bloklu)</h2>
        {det.length === 0 ? <p className="muted">Eğitim henüz tamamlanmadı.</p> : (
          <table className="t">
            <thead><tr><th>Model</th><th>mAP@0.5</th><th>mAP@0.5:0.95</th><th>Kesinlik</th><th>Duyarlılık</th><th>AP50 H. halys</th>
              <th>Sayım MAE</th><th>Sayım r</th><th>ms/görüntü</th><th>Parametre (M)</th><th>Eğitim (dk)</th></tr></thead>
            <tbody>{det.map(x => (
              <tr key={x.model} className={x.model === best ? 'best' : ''}>
                <td>{NAME[x.model] ?? x.model}</td><td>{n(x.mAP50)}</td><td>{n(x.mAP50_95)}</td><td>{n(x.precision)}</td><td>{n(x.recall)}</td>
                <td>{n(x.AP50_halyomorpha_halys)}</td><td>{n(x.count_mae, 2)}</td><td>{n(x.count_r)}</td><td>{n(x.ms_per_image, 1)}</td>
                <td>{n(x.params_M, 1)}</td><td>{n(x.train_minutes, 1)}</td></tr>))}</tbody>
          </table>)}
      </div>

      {r.review && <div className="card" style={{ marginBottom: '1rem' }}>
        <h2>İlk eğitilen tuzak modelleri, düzeltilmiş etiketlerle</h2>
        <p className="note">{r.review.frames} test karesinin kutuları tek tek gözle düzeltildi; işi yapay zekâ yaptı, uzman onayı yoktur. Yukarıdaki tablodan
          farklı olarak bu tablo otomatik etiketlerle uyumu değil, gerçeğe yakınlığı gösterir. İlk modeller 0,25 eşiğinde kare başına olması gerekenden 2–3 kat fazla saydığı için yukarıdaki yeni model eğitildi.</p>
        <table className="t"><thead><tr><th>Model</th><th>AP@{r.review.match_iou}</th><th>Kesinlik</th><th>Duyarlılık</th><th>Gerçek / kare</th><th>Sayılan / kare</th><th>Sayım MAE</th></tr></thead>
          <tbody>{Object.entries<any>(r.review.models).map(([m, v]) => (
            <tr key={m}><td>{NAME[m] ?? m}</td><td>{n(v.all.AP)}</td><td>{n(v.all.precision)}</td><td>{n(v.all.recall)}</td>
              <td>{n(v.all.true_per_frame, 1)}</td><td>{n(v.all.counted_per_frame, 1)}</td><td>{n(v.all.count_mae, 1)}</td></tr>))}</tbody></table>
      </div>}

      {r.tree && <div className="card" style={{ marginBottom: '1rem' }}>
        <h2>Ağaç modeli (doğa fotoğrafları)</h2>
        <p className="note">Test: eğitimde kullanılmamış {r.tree.models.agac_yolo11s?.photos} doğa fotoğrafı, IoU 0,5. Kutular yarı otomatik çizilip gözden geçirildi.
          Bunlar çoğunlukla yakın çekimdir; gerçek bahçe videosundaki başarı daha düşük olabilir ve henüz ölçülmedi.</p>
        <table className="t"><thead><tr><th>Model</th><th>Böceği bulma</th><th>Türü de doğru</th><th>Kesinlik</th><th>Kokarca bulma</th><th>Kokarca kesinliği</th><th>Boş yaprakta yanlış alarm</th><th>mAP@0.5</th></tr></thead>
          <tbody>{Object.entries<any>(r.tree.models).map(([m, v]) => (
            <tr key={m} className={m.startsWith('agac') ? 'best' : ''}><td>{m === 'agac_yolo11s' ? 'Ağaç modeli (YOLO11s)' : m === 'agac_yolo11n' ? 'Ağaç modeli, telefon (YOLO11n)' : 'Tuzak modeli (YOLO11s)'}</td>
              <td>{pct(v.recall_any)}</td><td>{pct(v.recall_species)}</td><td>{pct(v.precision_any)}</td><td>{pct(v.kokarca_recall)}</td><td>{pct(v.kokarca_precision)}</td><td>{v.empty_with_false_alarm ?? '—'} / {v.empty_photos ?? '—'}</td><td>{n(v.mAP50)}</td></tr>))}</tbody></table>
        {r.tree.shrink && <p className="note">Uzaktan çekim benzetimi: fotoğraf yarıya küçültülünce kokarcaların {pct(r.tree.shrink['0.5']?.kokarca_recall)}, dörtte bire küçültülünce {pct(r.tree.shrink['0.25']?.kokarca_recall)} kadarı bulunuyor.</p>}
      </div>}

      <div className="grid g3" style={{ marginBottom: '1rem' }}>
        <div className="card">
          <h2>Tür sınıflandırıcı</h2>
          {r.classifier ? <>
            <div className="stat"><span className="v">{pct(r.classifier.report.accuracy)}</span><span className="l">test doğruluğu ({r.classifier.n_test} görsel)</span></div>
            <table className="t"><thead><tr><th>Sınıf</th><th>F1</th><th>n</th></tr></thead><tbody>
              {r.classifier.labels.map((l: string) => <tr key={l}><td>{l}</td><td>{n(r.classifier.report[l]?.['f1-score'])}</td><td>{r.classifier.report[l]?.support}</td></tr>)}
            </tbody></table>
            {r.classifier.lookalike_confused_as_halys !== null && <p className="note">Benzer türlerin (Rhaphigaster vb.) kahverengi kokarca sanılma oranı: {pct(r.classifier.lookalike_confused_as_halys)}</p>}
          </> : <p className="muted">Henüz eğitilmedi.</p>}
        </div>
        <div className="card">
          <h2>SAHI (küçük nesne)</h2>
          {r.sahi ? <table className="t"><thead><tr><th></th><th>Tam görüntü</th><th>SAHI</th></tr></thead><tbody>
            <tr><td>Kesinlik</td><td>{n(r.sahi.tam.precision)}</td><td>{n(r.sahi.sahi.precision)}</td></tr>
            <tr><td>Duyarlılık</td><td>{n(r.sahi.tam.recall)}</td><td>{n(r.sahi.sahi.recall)}</td></tr>
            <tr><td>Küçük nesne duyarlılığı</td><td>{n(r.sahi.tam.small_object_recall)}</td><td>{n(r.sahi.sahi.small_object_recall)}</td></tr>
            <tr><td>ms/görüntü</td><td>{n(r.sahi.tam.ms_per_image, 0)}</td><td>{n(r.sahi.sahi.ms_per_image, 0)}</td></tr>
          </tbody></table> : <p className="muted">Henüz çalıştırılmadı.</p>}
        </div>
        <div className="card">
          <h2>Uç cihaz (ONNX, CPU)</h2>
          {r.edge?.length ? <table className="t"><thead><tr><th>Model</th><th>Boyut</th><th>MB</th><th>ms</th><th>mAP50</th></tr></thead><tbody>
            {r.edge.map((e: any) => <tr key={e.model + e.imgsz}><td>{NAME[e.model] ?? e.model}</td><td>{e.imgsz}</td><td>{n(e.size_MB, 1)}</td><td>{n(e.cpu_ms, 0)}</td><td>{n(e.mAP50)}</td></tr>)}
          </tbody></table> : <p className="muted">Henüz çalıştırılmadı.</p>}
          <p className="note">Raspberry Pi gibi GPU'suz bir cihazın tuzak başında çalışması senaryosu için CPU hız ölçümü.</p>
        </div>
      </div>

      <div className="grid g3" style={{ marginBottom: '1rem' }}>
        <div className="card">
          <h2>Haftalık yakalama tahmini</h2>
          {r.forecast ? <><table className="t"><thead><tr><th>Yöntem</th><th>MAE</th><th>R²</th></tr></thead><tbody>
            {Object.entries(r.forecast.metrics).map(([k, v]: any) => <tr key={k}><td>{k}</td><td>{n(v.MAE, 2)}</td><td>{n(v.R2)}</td></tr>)}
          </tbody></table><p className="note">Eğitim: {r.forecast.train_years?.join(', ')} · test: {r.forecast.test_year}. Sayımlar sentetik, hava verisi gerçek.</p></> : '—'}
        </div>
        <div className="card">
          <h2>Klasik CV ve YOLO</h2>
          {r.baseline?.status === 'bekliyor' ? <p className="muted">Elle etiket bekleniyor ({r.baseline.reason}).</p> : r.baseline ?
            <table className="t"><thead><tr><th></th><th>Kesinlik</th><th>Duyarlılık</th><th>F1</th></tr></thead><tbody>
              <tr><td>Klasik CV</td><td>{n(r.baseline.classical.precision)}</td><td>{n(r.baseline.classical.recall)}</td><td>{n(r.baseline.classical.f1)}</td></tr>
              <tr><td>YOLO</td><td>{n(r.baseline.yolo.precision)}</td><td>{n(r.baseline.yolo.recall)}</td><td>{n(r.baseline.yolo.f1)}</td></tr>
            </tbody></table> : '—'}
        </div>
        <div className="card">
          <h2>Asistan arama başarısı</h2>
          {r.rag ? <div className="grid g2"><div className="stat"><span className="v">{pct(r.rag.top1)}</span><span className="l">ilk sonuç doğru</span></div>
            <div className="stat"><span className="v">{pct(r.rag.top3)}</span><span className="l">ilk 3 içinde</span></div></div> : '—'}
          <p className="note">{r.rag?.n ?? 0} soruluk test seti.</p>
        </div>
      </div>

      <div className="grid g2 figs">
        {r.figures.filter((f: string) => FIG_TITLES[f]).map((f: string) => (
          <div className="card" key={f}><h3>{FIG_TITLES[f]}</h3><img src={figureUrl(f)} alt={f} loading="lazy" /></div>))}
      </div>
    </>
  )
}
