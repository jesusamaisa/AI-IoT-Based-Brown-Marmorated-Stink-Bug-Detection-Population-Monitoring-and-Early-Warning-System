/** Menü: web ve telefon aynı listeyi kullanır. */
import { t } from './lib/i18n'
export type NavItem = { to: string; label: string; icon: string }
export const NAV: { group: string; items: NavItem[] }[] = [
  { group: t('Her gün', 'Every day'), items: [
    { to: '/', label: t('Bugün', 'Today'), icon: '🏠' }, { to: '/tespit', label: t('Tespit', 'Detect'), icon: '🔍' }, { to: '/agac-tara', label: t('Ağaç tara', 'Scan a tree'), icon: '🌳' }, { to: '/canli', label: t('Canlı tarama', 'Live scan'), icon: '📹' },
    { to: '/bahce', label: t('Bahçe haritası', 'Orchard map'), icon: '🧭' }, { to: '/gunluk', label: t('Bahçe günlüğü', 'Journal'), icon: '📒' }, { to: '/haftalik', label: t('Haftalık rapor', 'Weekly report'), icon: '📨' }, { to: '/gecmis', label: t('Geçmiş', 'History'), icon: '🕘' }] },
  { group: t('Bilgi ve risk', 'Knowledge and risk'), items: [
    { to: '/turler', label: t('Türler ve zararları', 'Species and damage'), icon: '🐞' }, { to: '/tuzaklar', label: t('Tuzak izleme', 'Trap monitoring'), icon: '📈' }, { to: '/kameralar', label: t('Kameralar', 'Cameras'), icon: '📡' }, { to: '/duzce-sakarya', label: 'Düzce & Sakarya', icon: '🌰' },
    { to: '/harita', label: t('Risk haritası', 'Risk map'), icon: '🗺️' }, { to: '/risk', label: t('Risk simülatörü', 'Risk simulator'), icon: '🎚️' }, { to: '/asistan', label: t('Mücadele asistanı', 'Assistant'), icon: '💬' }, { to: '/uzman', label: t('Uzman görüşü', 'Ask an expert'), icon: '👨‍🔬' }] },
  { group: t('Proje', 'Project'), items: [{ to: '/sonuclar', label: t('Model sonuçları', 'Model results'), icon: '📊' }, { to: '/etiketleme', label: t('Etiketleme', 'Labelling'), icon: '🏷️' }] },
  { group: t('Yardım', 'Help'), items: [{ to: '/kilavuz', label: t('Nasıl kullanılır', 'How to use'), icon: '📖' }, { to: '/ayarlar', label: t('Ayarlar', 'Settings'), icon: '⚙️' }] },
]
export const titleOf = (path: string) => path === '/bahce-raporu' ? 'Bahçe raporu' : NAV.flatMap(g => g.items).find(n => n.to === path)?.label ?? 'Kokarca Dedektörü'
