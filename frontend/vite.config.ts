import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// เบราว์เซอร์เรียก /api ผ่านที่อยู่เดียวกับหน้าเว็บ cookie จึงเป็น SameSite=Strict ได้
// API_URL ใช้เมื่อ backend ไม่ได้อยู่ที่พอร์ต 8000
const api = { target: process.env.API_URL ?? 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [react()],
  build: {
    chunkSizeWarningLimit: 600, // ตัวแก้ไขโค้ดแยกเป็นไฟล์ที่โหลดเฉพาะหน้าที่ใช้
    assetsInlineLimit: 0, // CSP ของระบบจริงไม่ให้ใช้ฟอนต์แบบ data:
  },
  server: { proxy: { '/api': api } },
  preview: { proxy: { '/api': api } },
})
