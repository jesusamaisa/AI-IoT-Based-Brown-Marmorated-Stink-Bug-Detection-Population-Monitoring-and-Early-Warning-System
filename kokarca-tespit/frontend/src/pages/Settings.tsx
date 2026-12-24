import { Link } from 'react-router-dom'
import Account from '../components/Account'
import CommonSettings from '../components/CommonSettings'

/** Web ayarları (telefon uygulamasının ayrı bir ayar sayfası var) */
export default function Settings() {
  return <>
    <h1>Ayarlar</h1>
    <p className="lead">Görünüm bu tarayıcı için, yedek ise bu sunucudaki bahçeler için geçerlidir.</p>
    <div className="grid" style={{ maxWidth: 720 }}>
      <Account />
      <CommonSettings />
      <div className="card"><h2>Hakkında</h2><p style={{ margin: 0 }}>Kokarca Dedektörü web sürümü 1.4.0. Bitirme projesi olarak geliştirildi. <Link to="/sonuclar">Model sonuçları</Link>, <Link to="/kilavuz">kullanım kılavuzu</Link>.</p></div>
    </div>
  </>
}
