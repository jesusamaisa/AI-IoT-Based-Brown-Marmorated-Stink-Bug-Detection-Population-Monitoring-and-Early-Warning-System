/** Sunucuya erişim (web): sayfa zaten sunucudan geldiği için adres boştur. */
export const base = () => ''
export const online = () => true
export const TIMELAPSE = { list: '/api/timelapse', frame: (n: number) => `/api/timelapse/${n}.jpg` }
