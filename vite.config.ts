import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  build: {
    outDir: 'static/build',
    emptyOutDir: true,
    assetsInlineLimit: 0,
    rollupOptions: {
      input: 'frontend/main.ts',
      output: {
        entryFileNames: 'app.js',
        chunkFileNames: 'chunks/[name]-[hash].js',
        assetFileNames: (assetInfo) => {
          const name = assetInfo.names?.[0] ?? assetInfo.name ?? '';
          if (name.endsWith('.css')) return 'styles.css';
          return 'assets/[name]-[hash][extname]';
        },
      },
    },
  },
});
