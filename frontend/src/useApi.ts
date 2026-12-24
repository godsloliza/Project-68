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
      (error) => current && setResult((shown) => {
        const status = errorStatus(error)
        // โหลดซ้ำไม่สำเร็จเพราะเครือข่ายหรือเซิร์ฟเวอร์ ให้คงข้อมูลที่แสดงอยู่ไว้
        if (shown?.path === path && shown.data !== undefined && (status === 0 || status >= 500)) return shown
        return { path, error: errorText(error), status }
      }),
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
