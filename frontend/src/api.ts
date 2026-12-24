export type Role = 'student' | 'teacher' | 'admin'

export interface User {
  id: number
  email: string
  full_name: string
  student_code: string | null
  role: Role
  is_active: boolean
  must_change_password: boolean
  created_at: string
}

export interface TemporaryPassword {
  user: User
  temporary_password: string
}

export interface ImportPreview {
  rows: { line: number; email: string; full_name: string; student_code: string | null; errors: string[] }[]
  valid: number
  invalid: number
}

export interface Person {
  id: number
  full_name: string
}

export interface Course {
  id: number
  code: string
  name: string
  is_closed: boolean
  teacher: Person
  can_edit: boolean
}

export interface Section {
  id: number
  course_id: number
  course_code: string
  course_name: string
  name: string
  term: string
  teacher: Person
  is_closed: boolean
  course_closed: boolean
  can_manage: boolean
  join_code: string | null
  student_count: number | null
}

export type Student = Pick<User, 'id' | 'email' | 'full_name' | 'student_code' | 'is_active'>

export interface Dashboard {
  stats: Record<string, number>
  sections: Section[]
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

interface Options {
  method?: string
  body?: unknown
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const response = await send(path, options)
  return (response.status === 204 ? undefined : await response.json()) as T
}

/** รับไฟล์จาก API เช่น CSV */
export async function apiFile(path: string, options: Options = {}): Promise<Blob> {
  return (await send(path, options)).blob()
}

/** โหลดทุกหน้าของรายการ ใช้กับช่องเลือกที่ต้องมีครบทุกตัวเลือก */
export async function apiAll<T>(path: string): Promise<T[]> {
  const items: T[] = []
  const separator = path.includes('?') ? '&' : '?'
  for (;;) {
    const page = await api<Page<T>>(`${path}${separator}limit=100&offset=${items.length}`)
    items.push(...page.items)
    if (page.items.length === 0 || items.length >= page.total) return items
  }
}

async function send(path: string, { method = 'GET', body }: Options): Promise<Response> {
  const isFile = body instanceof Blob
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': isFile ? 'text/csv' : 'application/json' },
      body: body === undefined || isFile ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, OFFLINE)
  }
  if (response.ok) return response
  if (response.status === 401 && !path.startsWith('/auth/')) {
    window.dispatchEvent(new Event(SIGNED_OUT))
  }
  const detail = await response.json().then((problem) => problem.detail, () => null)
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
