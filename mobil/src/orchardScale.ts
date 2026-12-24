// 0 beyaz-yeşil, arttıkça sarıdan kızıla: renk yalnızca bu bahçedeki sayıyı gösterir, ilaçlama eşiği değildir
export const STEPS = [
  { min: 0, bg: '#dcedc8', fg: '#1b1b1b', label: '0' }, { min: 1, bg: '#ffe082', fg: '#1b1b1b', label: '1–2' },
  { min: 3, bg: '#ffb74d', fg: '#1b1b1b', label: '3–5' }, { min: 6, bg: '#e65100', fg: '#fff', label: '6–9' },
  { min: 10, bg: '#8e1b1b', fg: '#fff', label: '10+' },
]
export const step = (n: number) => [...STEPS].reverse().find(s => n >= s.min) ?? STEPS[0]
