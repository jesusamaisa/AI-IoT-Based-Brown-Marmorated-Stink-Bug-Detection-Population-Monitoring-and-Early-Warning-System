// Arka planda (uygulama kapalıyken) çalışan küçük betik: sunucudaki risk uyarılarına bakar, yenisi varsa telefona bildirim atar.
// Android en erken 15 dakikada bir izin verir; capacitor.config.json'da 6 saatte bir istenir. İçinde hiçbir anahtar yoktur.
function read(key) {
  try { const r = CapacitorKV.get(key); return (r && r.value !== undefined ? r.value : r) || '' } catch (e) { return '' }
}

// Uygulama ayarları buraya yazar (arka plan betiği localStorage'ı göremez)
addEventListener('ayar', (resolve, reject, args) => {
  try {
    CapacitorKV.set('server', String(args.server || ''))
    CapacitorKV.set('auth', String(args.auth || ''))
    CapacitorKV.set('on', args.on ? '1' : '0')
    if (args.seen) CapacitorKV.set('seen', JSON.stringify(args.seen))
    resolve()
  } catch (e) { reject(e) }
})

addEventListener('riskKontrol', async (resolve, reject) => {
  try {
    const server = read('server')
    if (read('on') !== '1' || !server) { resolve({ sent: 0, reason: 'kapalı ya da sunucu yok' }); return }
    const r = await fetch(server + '/api/alerts', read('auth') ? { headers: { Authorization: read('auth') } } : undefined)
    const data = await r.json()
    let seen = []
    try { seen = JSON.parse(read('seen') || '[]') } catch (e) { seen = [] }
    const fresh = (data.alerts || []).filter(a => seen.indexOf(a.key) < 0)
    if (fresh.length) {
      const a = fresh[0]
      CapacitorNotifications.schedule([{
        id: 1001, title: a.title, autoCancel: true, scheduleAt: new Date(Date.now() + 1000),
        body: (a.simulated ? '(simüle veri) ' : '') + a.text + (fresh.length > 1 ? ' Ve ' + (fresh.length - 1) + ' uyarı daha.' : ''),
      }])
      CapacitorKV.set('seen', JSON.stringify(seen.concat(fresh.map(x => x.key)).slice(-300)))
    }
    resolve({ sent: fresh.length })
  } catch (e) { resolve({ sent: 0, reason: String(e) }) } // sunucuya ulaşılamadı: bir sonraki sefere
})
