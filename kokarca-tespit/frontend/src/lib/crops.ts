/** Kahverengi kokarcanın beslendiği bitkilerden bazıları ve nereye bakılacağı. Model yalnızca böceği arar, bitkiyi tanımaz. */
import { t } from './i18n'
export const CROPS = [
  { id: 'findik', name: t('Fındık', 'Hazelnut'), look: t('Yaprak altlarına, çotanaklara ve bahçe kenarındaki ağaçlara bakın.', 'Check the undersides of leaves, the nut clusters and the trees at the edge.') },
  { id: 'elma', name: t('Elma, armut', 'Apple, pear'), look: t('Meyvelere, özellikle birbirine değen meyvelerin arasına ve kenar sıralara bakın.', 'Check the fruit, above all where fruits touch, and the edge rows.') },
  { id: 'seftali', name: t('Şeftali, nektarin', 'Peach, nectarine'), look: t('Meyve tutumundan sonra genç meyvelere ve yaprak altlarına bakın.', 'After fruit set, check young fruit and the undersides of leaves.') },
  { id: 'misir', name: t('Mısır', 'Maize'), look: t('Tarla kenarındaki bitkilerin koçanlarına ve koçan püskülüne bakın.', 'Check the ears and silks of plants at the field edge.') },
  { id: 'soya', name: t('Fasulye, soya', 'Beans, soybean'), look: t('Baklalara ve tarla kenarındaki bitkilere bakın.', 'Check the pods and the plants at the field edge.') },
  { id: 'sebze', name: t('Domates, biber', 'Tomato, pepper'), look: t('Olgunlaşan meyvelere ve yaprak altlarına bakın.', 'Check ripening fruit and the undersides of leaves.') },
  { id: 'uzum', name: t('Üzüm', 'Grape'), look: t('Salkımların içine ve sıra başlarına bakın.', 'Look inside the bunches and at the row ends.') },
]
const K = 'kokarca.urun'
export const getCrop = () => CROPS.find(c => c.id === localStorage.getItem(K)) ?? CROPS[0]
export const setCrop = (id: string) => localStorage.setItem(K, id)
