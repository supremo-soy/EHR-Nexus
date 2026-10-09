import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    rolldownOptions: {
      output: { codeSplitting: { groups: [
        { name: 'pdf-renderer', test: /node_modules[\\/]html2canvas/, priority: 20 },
        { name: 'pdf-writer', test: /node_modules[\\/]jspdf/, priority: 20 },
      ] } },
    },
  },
})
