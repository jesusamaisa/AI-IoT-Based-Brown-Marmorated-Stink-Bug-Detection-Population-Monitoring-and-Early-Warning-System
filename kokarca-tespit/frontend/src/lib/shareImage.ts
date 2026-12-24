/** Paylaşım görseli: kutulu fotoğraf + altında sayılar. Yeniden çizildiği için fotoğraftaki konum bilgisi (EXIF) taşınmaz. */
export async function shareImage(url: string, title: string, line: string): Promise<Blob> {
  const im = new Image(); im.src = url; await im.decode()
  const W = Math.min(1280, Math.max(720, im.width)), H = Math.round(im.height * W / im.width), f = Math.round(W / 26), pad = Math.round(f * 0.8)
  const c = document.createElement('canvas'), g = c.getContext('2d')!
  const font = (w: number, s: number) => `${w} ${s}px "Segoe UI", Roboto, sans-serif`
  g.font = font(400, f * 0.8)
  const words = line.split(' '), lines = ['']
  for (const w of words) { const t = `${lines.at(-1)} ${w}`.trim(); if (g.measureText(t).width > W - 2 * pad) lines.push(w); else lines[lines.length - 1] = t }
  const foot = pad * 2 + f * 1.4 + lines.length * f * 1.15 + f
  c.width = W; c.height = Math.round(H + foot)
  g.fillStyle = '#2b2118'; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, W, H)
  g.textBaseline = 'top'; let y = H + pad
  g.fillStyle = '#fff'; g.font = font(700, f); g.fillText(title, pad, y); y += f * 1.4
  g.fillStyle = '#e8dccb'; g.font = font(400, f * 0.8); for (const l of lines) { g.fillText(l, pad, y); y += f * 1.15 }
  g.fillStyle = '#b9a891'; g.font = font(400, f * 0.6)
  g.fillText(`Kokarca Dedektörü · ${new Date().toLocaleDateString('tr-TR')} · Yapay zekâ tahminidir, uzman kararı değildir.`, pad, y + f * 0.2)
  return new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('görsel hazırlanamadı')), 'image/jpeg', 0.88))
}
