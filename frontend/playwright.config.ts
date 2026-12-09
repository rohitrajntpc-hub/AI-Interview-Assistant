import { fileURLToPath } from 'node:url'
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  timeout: 90000,
  workers: 1,
  retries: 0,
  use: {
    ...devices['Desktop Chrome'],
    baseURL: 'http://localhost:5180',
    trace: 'retain-on-failure',
    launchOptions: { args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] },
  },
  webServer: [
    {
      command: process.platform === 'win32'
        ? '.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010'
        : '.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010',
      cwd: fileURLToPath(new URL('../backend', import.meta.url)),
      url: 'http://127.0.0.1:8010/health',
      env: { AI_MODE: 'mock', CORS_ORIGINS: 'http://localhost:5180' },
      timeout: 45000,
    },
    {
      command: 'npm run dev -- --port 5180 --bypass-lock',
      cwd: fileURLToPath(new URL('.', import.meta.url)),
      url: 'http://localhost:5180',
      env: { VITE_API_URL: 'http://localhost:8010' },
      timeout: 45000,
    },
  ],
})
