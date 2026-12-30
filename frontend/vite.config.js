import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig({
  plugins: [svelte()],
  server: {
    // Registry-claimed dev port — never the shared Vite default (5173).
    // The desktop app opens it under `tauri dev` (`devUrl`), so another
    // port would show an empty window.
    port: 5186,
    strictPort: true,
    watch: { ignored: ['**/src-tauri/**'] },
    proxy: {
      '/api': 'http://localhost:8002',
    },
  },
});
