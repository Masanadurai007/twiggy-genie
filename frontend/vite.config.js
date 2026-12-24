import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development the API and MCP server run on :8000; in production the backend serves this build itself.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': 'http://localhost:8000', '/mcp': 'http://localhost:8000' } },
  build: { outDir: 'dist', sourcemap: false },
})
