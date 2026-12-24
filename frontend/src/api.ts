export type Role = 'student' | 'teacher' | 'admin'

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  is_active: boolean
  created_at: string
}

export interface Course {
  id: number
  code: string
  name: string
  join_code: string | null
}

export interface Dashboard {
  stats: Record<string, number>
  courses: Course[]
}

export interface AuditLog {
  id: number
  created_at: string
  action: string
  actor: Pick<User, 'id' | 'email' | 'full_name'> | null
  target_user: Pick<User, 'id' | 'email' | 'full_name'> | null
  ip_address: string | null
  detail: Record<string, unknown>
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** ชื่อ event เมื่อ session หมดอายุหรือถูกยกเลิกระหว่างใช้งาน */
export const SIGNED_OUT = 'oj:signed-out'

export async function api<T>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? 'GET',
      headers: options.body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    })
  } catch {
    throw new ApiError(0, OFFLINE)
  }
  if (response.ok) {
    return (response.status === 204 ? undefined : await response.json()) as T
  }
  if (response.status === 401 && !path.startsWith('/auth/')) {
    window.dispatchEvent(new Event(SIGNED_OUT))
  }
  const detail = await response.json().then((body) => body.detail, () => null)
  throw new ApiError(response.status, typeof detail === 'string' ? detail : fallback(response.status))
}

// คำสั่งเปิดระบบแสดงเฉพาะตอนพัฒนา ผู้ใช้ทั่วไปทำตามไม่ได้
const OFFLINE = import.meta.env.DEV
  ? 'เซิร์ฟเวอร์ API ยังไม่ทำงาน ให้รัน .\\start.cmd ในโฟลเดอร์หลักของโปรเจกต์ แล้วกดลองใหม่'
  : 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาตรวจสอบเครือข่ายหรือลองใหม่ในอีกสักครู่'

function fallback(status: number): string {
  // proxy ตอบ 502 หรือ 504 เมื่อติดต่อ backend ไม่ได้ ส่วน 500 มาจาก backend เอง
  if (status === 502 || status === 504) return OFFLINE
  return status === 422
    ? 'ข้อมูลไม่ถูกต้อง กรุณาตรวจสอบแล้วลองใหม่'
    : 'ระบบทำงานผิดพลาด กรุณาลองใหม่อีกครั้ง'
}

export function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : fallback(500)
}
