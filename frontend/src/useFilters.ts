import { useCallback } from 'react'
import { useSearchParams } from 'react-router'

/** ตัวกรองอยู่ใน URL การ์ดหน้าภาพรวมจึงลิงก์มาหารายการที่กรองแล้วได้ */
export function useFilters() {
  const [params, setParams] = useSearchParams()
  const get = (name: string) => params.get(name) ?? ''
  const set = useCallback(
    (values: Record<string, string>) => setParams((old) => {
      const next = new URLSearchParams(old)
      for (const [name, value] of Object.entries(values)) {
        if (value) next.set(name, value)
        else next.delete(name)
      }
      return next
    }, { replace: true }),
    [setParams],
  )
  return { get, set }
}
