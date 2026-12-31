import { defineConfig, devices } from '@playwright/test';

// Registry-claimed Vite dev port — never the shared default (5173).
const PORT = 5186;
const BUILD = 'node_modules/.cache/e2e';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  // The tests load the built page, not the dev server: that one reloads
  // the page when a source file changes, which failed tests at random.
  // The build has a folder of its own, so another build cannot replace it
  // during a run, and a dev server already on the port is never reused.
  // No backend is needed: every /api call is stubbed per-spec (see
  // e2e/_helpers.js).
  webServer: {
    command:
      `corepack pnpm exec vite build --outDir ${BUILD} --emptyOutDir && ` +
      `corepack pnpm exec vite preview --outDir ${BUILD} ` +
      `--port ${PORT} --strictPort`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
