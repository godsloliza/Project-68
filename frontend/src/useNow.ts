import { useEffect, useState } from 'react'

/** เวลาปัจจุบันที่อัปเดตทุกครึ่งนาที ใช้แสดงเวลาที่เหลือเท่านั้น การรับส่งตัดสินที่เซิร์ฟเวอร์ */
export function useNow(): number {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(timer)
  }, [])
  return now
}
