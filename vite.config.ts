import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  build: {
    outDir: 'static/build',
    emptyOutDir: true,
    rollupOptions: {
      input: 'frontend/main.ts',
      output: { entryFileNames: 'app.js', assetFileNames: 'styles[extname]' },
    },
  },
});
