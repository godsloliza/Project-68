import type { AuditLog, Role } from './api'
import { ROLE_NAMES } from './auth'

export const ACTIONS: Record<string, string> = {
  login_success: 'เข้าสู่ระบบสำเร็จ',
  login_failed: 'เข้าสู่ระบบไม่สำเร็จ',
  login_blocked: 'ลองผิดหลายครั้งจนถูกระงับ',
  logout: 'ออกจากระบบ',
  password_changed: 'เปลี่ยนรหัสผ่าน',
  password_change_failed: 'เปลี่ยนรหัสผ่านไม่สำเร็จ',
  password_reset: 'ออกหรือตั้งรหัสผ่านใหม่ให้บัญชี',
  user_created: 'สร้างบัญชี',
  user_updated: 'แก้ไขบัญชี',
  users_imported: 'นำเข้านักศึกษา',
  role_changed: 'เปลี่ยนสิทธิ์',
  status_changed: 'เปลี่ยนสถานะบัญชี',
  course_created: 'สร้างวิชา',
  course_updated: 'แก้ไขวิชา',
  course_status_changed: 'เปลี่ยนสถานะวิชา',
  section_created: 'เพิ่มกลุ่มเรียน',
  section_updated: 'แก้ไขกลุ่มเรียน',
  section_status_changed: 'เปลี่ยนสถานะกลุ่มเรียน',
  join_code_changed: 'สร้างรหัสเข้าร่วมใหม่',
  join_code_disabled: 'ปิดรหัสเข้าร่วม',
  student_joined: 'นักศึกษาเข้าร่วมวิชา',
  student_added: 'เพิ่มนักศึกษาเข้ากลุ่ม',
  student_removed: 'นำนักศึกษาออกจากกลุ่ม',
  assignment_created: 'สร้างงาน',
  assignment_updated: 'แก้ไขงาน',
  assignment_status_changed: 'เปลี่ยนสถานะงาน',
  schedule_set: 'กำหนดเวลางาน',
  schedule_removed: 'เอางานออกจากกลุ่ม',
  test_case_created: 'เพิ่ม test case',
  test_case_updated: 'แก้ไข test case',
  test_case_deleted: 'ลบ test case',
  test_cases_reordered: 'เรียง test case ใหม่',
  submission_created: 'ส่งโค้ด',
  submission_downloaded: 'ดาวน์โหลดโค้ดของนักศึกษา',
  submission_rechecked: 'สั่งตรวจซ้ำ',
  assignment_rechecked: 'สั่งตรวจซ้ำทั้งงาน',
  grade_updated: 'แก้คะแนนหรือความเห็น',
  trial_started: 'ทดลองรันด้วยเฉลย',
}

const REASONS: Record<string, string> = {
  wrong_password: 'รหัสผ่านไม่ถูกต้อง',
  unknown_account: 'ไม่มีบัญชีนี้',
  account_disabled: 'บัญชีถูกปิดใช้งาน',
  local_command: 'จากเครื่องเซิร์ฟเวอร์',
  admin: 'โดยผู้ดูแลระบบ',
}

const FIELDS: Record<string, string> = {
  email: 'อีเมล',
  full_name: 'ชื่อ',
  student_code: 'รหัสนักศึกษา',
  title: 'ชื่องาน',
  description: 'โจทย์',
  allowed_languages: 'ภาษา',
  max_score: 'คะแนนเต็ม',
  late_penalty_percent: 'การหักคะแนนส่งช้า',
  max_attempts: 'จำนวนครั้งที่ส่งได้',
  time_limit_ms: 'เวลารัน',
  memory_limit_mb: 'หน่วยความจำ',
}
const ASSIGNMENT_STATUS: Record<string, string> = { draft: 'ฉบับร่าง', published: 'เผยแพร่', closed: 'ปิด' }

export function describe({ detail }: AuditLog): string {
  const parts: string[] = []
  if (typeof detail.reason === 'string' && detail.reason) parts.push(REASONS[detail.reason] ?? detail.reason)
  if ('to' in detail) parts.push(`${ROLE_NAMES[detail.from as Role]} เป็น ${ROLE_NAMES[detail.to as Role]}`)
  if ('role' in detail) parts.push(ROLE_NAMES[detail.role as Role])
  if ('is_active' in detail) parts.push(detail.is_active ? 'เปิดใช้งาน' : 'ปิดใช้งาน')
  if (Array.isArray(detail.fields)) parts.push(`แก้ ${detail.fields.map((field) => FIELDS[field] ?? field).join(', ')}`)
  if ('count' in detail) parts.push(`${detail.count} คน`)
  if ('course' in detail) parts.push(String(detail.course))
  if ('section' in detail) parts.push(`กลุ่ม ${detail.section}`)
  if ('assignment' in detail) parts.push(String(detail.assignment))
  if ('attempt' in detail) parts.push(`ครั้งที่ ${detail.attempt}`)
  if ('status_to' in detail) parts.push(`เป็น${ASSIGNMENT_STATUS[String(detail.status_to)] ?? ''}`)
  if ('score_to' in detail && detail.score_from !== detail.score_to) parts.push(`คะแนน ${detail.score_from ?? 'ว่าง'} เป็น ${detail.score_to ?? 'ว่าง'}`)
  if ('is_closed' in detail) parts.push(detail.is_closed ? 'ปิด' : 'เปิด')
  return parts.join(' ')
}

export const actionName = (action: string) => ACTIONS[action] ?? action
