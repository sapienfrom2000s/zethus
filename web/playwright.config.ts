import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'browser-tests',
  use: {
    baseURL: 'http://localhost:4173',
    // Uses the Chrome of this computer, so there is no browser to download.
    channel: 'chrome',
  },
  webServer: {
    command: 'npm run build && npm run preview -- --strictPort',
    url: 'http://localhost:4173',
  },
})
