import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // Same-origin API in dev, so no CORS and no token exposure to other origins.
  server: { proxy: { '/api': process.env.API_TARGET ?? 'http://localhost:8000' } },
})
