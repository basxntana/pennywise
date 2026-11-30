import { defineConfig, devices } from '@playwright/test'

// Runs against its own database (pennywise_e2e) and ports, so dev data is never touched.
// One-time: createdb pennywise_e2e
const API = 8001
const WEB = 5174

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  retries: 0,
  use: { baseURL: `http://localhost:${WEB}`, trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] }, grepInvert: /@mobile/ },
    { name: 'mobile', use: { ...devices['Pixel 7'] }, grep: /@mobile/ },
  ],
  webServer: [
    {
      command: `uv run alembic upgrade head && uv run uvicorn app.main:app --port ${API}`,
      cwd: '../backend',
      env: { DATABASE_URL: 'postgresql+psycopg://localhost/pennywise_e2e', RATE_LIMIT_ENABLED: 'false' },
      url: `http://localhost:${API}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      // --bypass-lock: a normal dev server on :5173 may be running; this one uses its own port.
      command: `npx vite --port ${WEB} --strictPort --bypass-lock`,
      env: { API_TARGET: `http://localhost:${API}` },
      url: `http://localhost:${WEB}`,
      reuseExistingServer: false,
    },
  ],
})
