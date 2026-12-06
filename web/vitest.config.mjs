import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// Component tests run separately from `node --test` (npm test): the latter
// covers pure JS modules, this runner covers JSX + DOM behaviour.
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['tests/components/**/*.test.jsx'],
    setupFiles: ['tests/components/setup.js'],
    css: false,
    restoreMocks: true,
  },
});
