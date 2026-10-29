import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { bundleReport } from './build/bundle-report.mjs'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), bundleReport({initialBudget:550000,chunkBudget:500000})],
  server: {
    proxy: {
      '/api': { target: 'http://127.0.0.1:5000', changeOrigin: true },
    },
  },
  build: {
    manifest: true,
    rolldownOptions: {
      output: { codeSplitting: { groups: [
        { name: 'identity-sdk', test: /node_modules[\\/]@firebase[\\/]auth/, priority: 20 },
        { name: 'pdf-renderer', test: /node_modules[\\/]html2canvas/, priority: 20 },
        { name: 'pdf-writer', test: /node_modules[\\/]jspdf/, priority: 20 },
      ] } },
    },
  },
})
