import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'

export default defineConfig({
  plugins: [
    svelte({
      onwarn(warning, handler) {
        if (warning.code.startsWith('a11y-')) return
        handler(warning)
      }
    })
  ],
  server: {
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
      '/ws': { target: 'ws://localhost:8000', ws: true },
      '/ph': { target: 'http://localhost:8000', changeOrigin: true },
      '/dl': { target: 'http://localhost:8000', changeOrigin: true }
    }
  },
  build: {
    outDir: '../frontend_dist',
    chunkSizeWarningLimit: 1600
  }
})
