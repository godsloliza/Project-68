import { defineConfig } from '@playwright/test'

// ต้องเปิด docker-compose.test.yml ก่อน ชุดทดสอบใช้ฐานข้อมูล judge_e2e และพอร์ตของตัวเอง
const API = 'http://127.0.0.1:8100'
const WEB = 'http://127.0.0.1:5174'
const python = process.env.PYTHON ?? (process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : '.venv/bin/python')

export default defineConfig({
  testDir: 'e2e',
  outputDir: 'node_modules/.playwright',
  fullyParallel: true,
  workers: 3,
  timeout: 30_000,
  expect: { timeout: 7_000 },
  reporter: 'list',
  // ใช้ Edge ที่มากับ Windows จึงไม่ต้องดาวน์โหลดเบราว์เซอร์
  use: { baseURL: WEB, channel: 'msedge', trace: 'off', screenshot: 'only-on-failure' },
  webServer: [
    { command: `"${python}" tests/e2e_server.py`, cwd: '../backend', url: `${API}/api/health`, timeout: 120_000, reuseExistingServer: false },
    { command: 'npx vite --host 127.0.0.1 --port 5174 --strictPort', env: { API_URL: API }, url: WEB, reuseExistingServer: false },
  ],
})
