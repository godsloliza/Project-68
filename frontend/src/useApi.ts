import { useCallback, useEffect, useState } from 'react'
import { api, errorStatus, errorText } from './api'

/**
 * โหลดข้อมูลจาก API และโหลดใหม่เมื่อ path เปลี่ยน
 * reload โหลดซ้ำโดยยังแสดงข้อมูลเดิม ส่วน retry ใช้หลังโหลดไม่สำเร็จ
 * load ต้องเป็นฟังก์ชันที่ประกาศนอก component
 */
export function useApi<T>(path: string, load: (path: string) => Promise<T> = api) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string; status?: number } | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let current = true
    load(path).then(
      (data) => current && setResult({ path, data }),
      (error) => current && setResult({ path, error: errorText(error), status: errorStatus(error) }),
    )
    return () => {
      current = false
    }
  }, [path, attempt, load])

  const reload = useCallback(() => setAttempt((n) => n + 1), [])
  const retry = useCallback(() => {
    setResult(null)
    reload()
  }, [reload])
  const ready = result?.path === path ? result : null
  return { data: ready?.data, error: ready?.error, status: ready?.status, loading: ready === null, retry, reload }
}
