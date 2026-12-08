import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  // Relative asset paths so the build works from any static host sub-path (e.g. GitHub Pages).
  base: './',
  plugins: [react()],
  // The web container keeps Vite's cache outside the bind-mounted checkout.
  cacheDir: process.env.VITE_CACHE_DIR,
  server: {
    // The browser only ever talks to its own origin; the dev server forwards /api to the backend.
    // Compose sets VITE_API_PROXY=http://api:8000; on the host the API runs on :8000.
    proxy: { '/api': process.env.VITE_API_PROXY ?? 'http://localhost:8000' },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}', 'scripts/**/*.test.ts'],
  },
})
