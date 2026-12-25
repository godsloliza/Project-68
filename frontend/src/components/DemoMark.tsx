import { useApi } from '../useApi'

/** ป้ายที่ขึ้นเฉพาะเมื่อ API เปิดด้วยโหมดสาธิต */
export function DemoMark() {
  const { data } = useApi<{ demo: boolean }>('/health')
  return data?.demo ? <span className="demo-mark">ระบบสาธิต</span> : null
}
