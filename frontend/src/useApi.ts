import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from './api'

/** โหลดข้อมูลจาก API และโหลดใหม่เมื่อ path เปลี่ยน */
export function useApi<T>(path: string) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string } | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let current = true
    api<T>(path).then(
      (data) => current && setResult({ path, data }),
      (error) => current && setResult({ path, error: errorText(error) }),
    )
    return () => {
      current = false
    }
  }, [path, attempt])

  const retry = useCallback(() => {
    setResult(null)
    setAttempt((n) => n + 1)
  }, [])
  const ready = result?.path === path ? result : null
  return { data: ready?.data, error: ready?.error, loading: ready === null, retry }
}
