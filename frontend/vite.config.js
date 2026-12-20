import { defineConfig } from 'vite';

export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          auth: ['@supabase/supabase-js'],
          react: ['react', 'react-dom/client'],
        },
      },
    },
  },
});
