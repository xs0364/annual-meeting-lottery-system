import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const proxy = {
  '/api': 'http://127.0.0.1:18100',
  '/ws': { target: 'ws://127.0.0.1:18100', ws: true },
}

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 15173,
    strictPort: true,
    allowedHosts: true,
    proxy,
  },
  preview: {
    host: '0.0.0.0',
    port: 15173,
    strictPort: true,
    allowedHosts: true,
    proxy,
  },
})
