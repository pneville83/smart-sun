import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// El proxy hace que el navegador pida /health a su propio origen (5173)
// y Vite lo reenvíe al backend (8000). Sin CORS y sin cookies raras.
// En producción, Vercel hará lo mismo con un rewrite.
export default defineConfig({
  plugins: [react()],
  server: {
    // Escucha en toda la red local para poder probar desde el celular.
    host: true,
    proxy: {
      // Todo lo que empieza por /api va al backend.
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
    },
  },
})
