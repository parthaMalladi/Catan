import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    // Forward /api requests to Django. Keep this object form: the string
    // shorthand rewrites the Host header, which makes Django's CSRF check fail.
    proxy: { '/api': { target: 'http://127.0.0.1:8000' } },
  },
})