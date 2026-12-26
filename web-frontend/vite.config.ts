import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const src = (path: string) => fileURLToPath(new URL(`./src${path}`, import.meta.url))

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    // The same as "paths" in tsconfig.app.json
    alias: {
      '@features': src('/features'),
      '@shared': src('/shared'),
      '@core': src('/core'),
      '@': src(''),
    },
  },
  server: {
    port: 5173,
    host: true, // Allow external access (for ngrok, etc.)
    allowedHosts: [
      'clifton-shopworn-unprecipitantly.ngrok-free.dev',
      'localhost',
      '.localhost'
    ],
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      }
    }
  }
})
