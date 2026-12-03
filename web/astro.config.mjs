// @ts-check
import { defineConfig } from 'astro/config';

import solidJs from '@astrojs/solid-js';

// In development the API runs separately on :8000; proxying keeps the session cookie same-origin.
export default defineConfig({
  integrations: [solidJs()],
  vite: { server: { proxy: { '/api': 'http://localhost:8000' } } },
});
