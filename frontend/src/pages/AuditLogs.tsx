import { useState } from 'react'
import type { AuditLog, Role } from '../api'
import { ROLE_NAMES } from '../auth'
import { PagedList } from '../components/PagedList'

const ACTIONS: Record<string, string> = {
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
}

const REASONS: Record<string, string> = {
  wrong_password: 'รหัสผ่านไม่ถูกต้อง',
  unknown_account: 'ไม่มีบัญชีนี้',
  account_disabled: 'บัญชีถูกปิดใช้งาน',
  local_command: 'จากเครื่องเซิร์ฟเวอร์',
  admin: 'โดยผู้ดูแลระบบ',
}

const TIME = new Intl.DateTimeFormat('th-TH', { dateStyle: 'medium', timeStyle: 'medium' })

const FIELDS: Record<string, string> = { email: 'อีเมล', full_name: 'ชื่อ', student_code: 'รหัสนักศึกษา' }

function describe({ detail }: AuditLog): string {
  const parts: string[] = []
  if (typeof detail.reason === 'string') parts.push(REASONS[detail.reason] ?? detail.reason)
  if ('to' in detail) parts.push(`${ROLE_NAMES[detail.from as Role]} เป็น ${ROLE_NAMES[detail.to as Role]}`)
  if ('role' in detail) parts.push(ROLE_NAMES[detail.role as Role])
  if ('is_active' in detail) parts.push(detail.is_active ? 'เปิดใช้งาน' : 'ปิดใช้งาน')
  if (Array.isArray(detail.fields)) parts.push(`แก้${detail.fields.map((field) => FIELDS[field] ?? field).join(', ')}`)
  if ('count' in detail) parts.push(`${detail.count} คน`)
  if ('course' in detail) parts.push(String(detail.course))
  if ('section' in detail) parts.push(`กลุ่ม ${detail.section}`)
  if ('is_closed' in detail) parts.push(detail.is_closed ? 'ปิด' : 'เปิด')
  return parts.join(' ')
}

export function AuditLogs() {
  const [action, setAction] = useState('')
  const path = action ? `/audit-logs?action=${action}` : '/audit-logs'

  return (
    <>
      <h1>บันทึกการใช้งาน</h1>
      <div className="filter">
        <label htmlFor="action">เหตุการณ์</label>
        <select id="action" className="form-select" value={action} onChange={(event) => setAction(event.target.value)}>
          <option value="">ทั้งหมด</option>
          {Object.entries(ACTIONS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </div>
      <section className="panel">
        <PagedList<AuditLog> key={path} path={path} icon="bi-journal-text" empty="ไม่มีบันทึกที่ตรงกับตัวกรองนี้">
          {(logs) => (
            <table className="table rows">
              <thead>
                <tr>
                  <th scope="col">เวลา</th>
                  <th scope="col">เหตุการณ์</th>
                  <th scope="col">ผู้ทำรายการ</th>
                  <th scope="col">บัญชีที่เกี่ยวข้อง</th>
                  <th scope="col">IP</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td data-label="เวลา">{TIME.format(new Date(log.created_at))}</td>
                    <td data-label="เหตุการณ์">
                      {ACTIONS[log.action] ?? log.action}
                      <small>{describe(log)}</small>
                    </td>
                    <td data-label="ผู้ทำรายการ">{log.actor?.email ?? '-'}</td>
                    <td data-label="บัญชีที่เกี่ยวข้อง">{log.target_user?.email ?? '-'}</td>
                    <td data-label="IP">{log.ip_address ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </PagedList>
      </section>
    </>
  )
}
