import fs from 'node:fs';
import { chromium, defineConfig } from '@playwright/test';

const bundledChromiumAvailable = (() => {
  try {
    return fs.existsSync(chromium.executablePath());
  } catch {
    return false;
  }
})();

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 45_000,
  reporter: process.env.CI ? [['list'], ['github']] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:4179',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: bundledChromiumAvailable ? {} : { channel: 'chrome' },
    },
  ],
  webServer: process.env.E2E_NO_WEBSERVER
    ? undefined
    : {
        command: 'npm run preview -- --host localhost --port 4179 --strictPort',
        url: 'http://localhost:4179',
        reuseExistingServer: false,
        timeout: 30_000,
      },
});
