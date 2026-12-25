import type { AiCounts, AiPolicy } from './ai'
import type { SimilarityTotals, Work } from './report'
import type { Breakdown, RubricSummary } from './rubric'

export type Role = 'student' | 'teacher' | 'admin'

export interface User {
  id: number
  email: string
  full_name: string
  /** เลขรุ่นของรูป ว่างเมื่อไม่มีรูป */
  avatar: string | null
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
  avatar?: string | null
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
  work: Work
  trend: { day: string; submissions: number }[]
  /** งานล่าสุดที่มีคะแนนแล้ว */
  scores: { id: number; title: string; average_percent: number; graded: number }[]
  similarity?: SimilarityTotals
  ai?: AiCounts
}

export type Language = 'python' | 'c' | 'cpp' | 'java' | 'csharp'
export type Phase = 'upcoming' | 'open' | 'late' | 'ended'

export interface Assignment {
  id: number
  course_id: number
  course_code: string
  course_name: string
  title: string
  description: string
  allowed_languages: Language[]
  status: 'draft' | 'published' | 'closed'
  max_score: number
  late_penalty_percent: number
  max_attempts: number | null
  time_limit_ms: number
  memory_limit_mb: number
  /** ว่างเมื่ออาจารย์ยังไม่ได้กำหนด */
  ai_policy: AiPolicy | null
  can_edit: boolean
  opens_at: string | null
  due_at: string | null
  late_until: string | null
  phase: Phase | null
  attempts: number
  last_submitted_at: string | null
  last_submission_id: number | null
  last_status: string | null
  score: number | null
  student_count: number
  submitted_count: number
  unscheduled_sections: number
  /** ว่างเมื่องานคิดคะแนนจากชุดทดสอบอย่างเดียว */
  rubric: RubricSummary | null
}

export interface Schedule {
  section_id: number
  section_name: string
  term: string
  student_count: number
  submitted_count: number
  opens_at: string | null
  due_at: string | null
  late_until: string | null
  phase: Phase | null
}

export interface TestCase {
  id: number
  position: number
  input_data: string | null
  expected_output: string | null
  is_hidden: boolean
  weight: number
  compare_mode: 'trim' | 'exact' | 'numeric'
  tolerance: number | null
}

export interface Submission {
  id: number
  assignment_id: number
  assignment_title: string
  course_code: string
  max_score: number
  section_name: string | null
  student: Student
  attempt: number
  is_latest: boolean
  language: Language
  status: string
  score: number | null
  auto_score: number | null
  is_overridden: boolean
  outdated: boolean
  is_late: boolean
  late_penalty_percent: number
  submitted_at: string
}

export interface SubmissionDetail extends Submission {
  files: { id: number; path: string; size: number; sha256: string }[]
  check: Check | null
  analysis: Analysis | null
  breakdown: Breakdown | null
  override_reason: string
  feedback: string
}

/** คำแนะนำคุณภาพโค้ด มีผลต่อคะแนนเฉพาะงานที่ให้น้ำหนักด้านคุณภาพ */
export interface Analysis {
  status: 'queued' | 'running' | 'done' | 'failed'
  tool: string
  version: string
  issues: Issue[]
}

export interface Issue {
  path: string
  line: number
  rule: string
  message: string
}

export interface TestResult {
  position: number
  is_hidden: boolean
  weight: number
  verdict: string
  /** ว่างเมื่อเป็นชุดที่ซ่อนและผู้ดูเป็นนักศึกษา */
  time_ms: number | null
  memory_kb: number | null
  input_data: string | null
  expected_output: string | null
  output: string | null
  error_output: string | null
}

export interface Check {
  status: 'queued' | 'compiling' | 'running' | 'done' | 'failed'
  done_tests: number
  total_tests: number
  verdict: string | null
  compile_output: string
  finished_at: string | null
  outdated: boolean
  results: TestResult[]
}

export interface Trial {
  id: number
  language: Language
  created_at: string
  check: Check
}

export interface Judging {
  latest: number
  waiting: number
  failed: number
  outdated: number
}

export interface Judge {
  online: boolean
  languages: { language: Language; version: string | null; rule: string }[]
}

export interface RosterRow {
  student: Student
  section_name: string
  attempts: number
  submission_id: number | null
  submitted_at: string | null
  is_late: boolean | null
  status: string | null
  language: Language | null
  score: number | null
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
  // ไฟล์และฟอร์มส่งตามเดิม โดยให้เบราว์เซอร์ใส่ Content-Type ของฟอร์มเอง
  const raw = body instanceof Blob || body instanceof FormData
  const type = body instanceof Blob ? (body.type.startsWith('image/') ? body.type : 'text/csv') : raw ? undefined : 'application/json'
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body !== undefined && type ? { 'Content-Type': type } : undefined,
      body: body === undefined || raw ? body : JSON.stringify(body),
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

export const errorStatus = (error: unknown) => (error instanceof ApiError ? error.status : 500)
