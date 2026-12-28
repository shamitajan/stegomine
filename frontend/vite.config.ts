import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The security policy blocks inlined assets, so every asset stays a separate file.
  build: { assetsInlineLimit: 0 },
  // The API checks that Origin matches Host, so the proxy must keep the original Host.
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false } } },
})
