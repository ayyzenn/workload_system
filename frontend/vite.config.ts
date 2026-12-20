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
    // Listen on all interfaces so same-LAN colleagues can open the UI.
    // `run.py` also passes `--host 0.0.0.0`; keep this so `npm run dev` alone is LAN-safe.
    host: '0.0.0.0',
    port: 8085,
    strictPort: true,
  },
})
