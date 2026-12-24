import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // geliştirme: ana projenin arka ucu 8000'de çalışıyorsa /api oraya gider
  server: { port: 5174, proxy: { '/api': 'http://127.0.0.1:8000' } },
  optimizeDeps: { exclude: ['onnxruntime-web'] },
  build: { chunkSizeWarningLimit: 2000 },
})
