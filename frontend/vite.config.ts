import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// En desarrollo (npm run dev) las llamadas a la API van al backend local.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
  test: { environment: 'jsdom' },
})
