import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

export default defineConfig({
  root: fileURLToPath(new URL('.', import.meta.url)),
  plugins: [react()],
  resolve: { alias: { '@': fileURLToPath(new URL('../src', import.meta.url)) } },
  server: { host: '0.0.0.0', port: 5173, fs: { allow: ['..'] }, proxy: { '/api': 'http://127.0.0.1:8000' } },
  build: { outDir: '../dist', emptyOutDir: true },
});
