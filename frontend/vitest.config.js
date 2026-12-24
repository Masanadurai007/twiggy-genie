import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

// UI tests run against a REAL backend: TEST_API_URL=http://localhost:8000 npm test
export default defineConfig({
  plugins: [react()],
  define: { 'import.meta.env.VITE_API_URL': JSON.stringify(process.env.TEST_API_URL || 'http://localhost:8000') },
  test: { environment: 'jsdom', setupFiles: ['./src/__tests__/setup.js'], testTimeout: 30000, hookTimeout: 30000 },
})
