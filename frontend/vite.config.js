import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server proxies /api to the Django backend (port 8011).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    host: true,
    proxy: {
      '/api': { target: process.env.VITE_API_TARGET || 'http://localhost:8011', changeOrigin: true },
    },
  },
})
