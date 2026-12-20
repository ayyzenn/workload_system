import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    // Optional hot-reload UI: `npm run dev` while docker-compose.dev.yml runs
    // the backend. /api goes to the dev stack's backend port, like nginx does.
    host: '0.0.0.0',
    port: 8085,
    strictPort: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8001', changeOrigin: false },
      '/health': { target: 'http://127.0.0.1:8001', changeOrigin: false },
    },
  },
})
