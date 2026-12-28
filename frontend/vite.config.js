import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// troca o endereco local do sitemap, em robots.txt, pelo da API configurada no build
function enderecosDePublicacao() {
  let api
  return {
    name: 'enderecos-de-publicacao',
    apply: 'build',
    configResolved(config) {
      api = config.env.VITE_API_URL || ''
      if (!process.env.CF_PAGES) return
      // sem elas o site publicado apontaria para o localhost
      for (const nome of ['VITE_API_URL', 'VITE_SITE_URL']) {
        if (!config.env[nome]?.startsWith('https://')) {
          throw new Error(`Configure ${nome} no Cloudflare Pages (https://...). Ver PUBLICAR.md`)
        }
      }
    },
    writeBundle({ dir }) {
      if (!api) return
      const arquivo = join(dir, 'robots.txt')
      const texto = readFileSync(arquivo, 'utf8')
      writeFileSync(arquivo, texto.replace('http://localhost:8000', new URL(api).origin))
    },
  }
}

export default defineConfig({
  plugins: [react(), enderecosDePublicacao()],
  server: { port: 5173, open: false },
  build: {
    target: 'es2019',
    rollupOptions: {
      output: {
        // separa a biblioteca do codigo da aplicacao para melhorar o cache
        manualChunks: {
          vendor: ['react', 'react-dom', 'react-router-dom'],
          http: ['axios'],
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/setupTests.js',
  },
})
