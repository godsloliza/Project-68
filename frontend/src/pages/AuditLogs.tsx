import { useState } from 'react'
import type { AuditLog, Page, Role } from '../api'
import { ROLE_NAMES } from '../auth'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { useApi } from '../useApi'

const LIMIT = 20

const ACTIONS: Record<string, string> = {
  login_success: 'เข้าสู่ระบบสำเร็จ',
  login_failed: 'เข้าสู่ระบบไม่สำเร็จ',
  login_blocked: 'ลองผิดหลายครั้งจนถูกระงับ',
  logout: 'ออกจากระบบ',
  password_changed: 'เปลี่ยนรหัสผ่าน',
  password_change_failed: 'เปลี่ยนรหัสผ่านไม่สำเร็จ',
  password_reset: 'ตั้งรหัสผ่านใหม่จากเครื่องเซิร์ฟเวอร์',
  role_changed: 'เปลี่ยนสิทธิ์',
  status_changed: 'เปลี่ยนสถานะบัญชี',
}

const REASONS: Record<string, string> = {
  wrong_password: 'รหัสผ่านไม่ถูกต้อง',
  unknown_account: 'ไม่มีบัญชีนี้',
  account_disabled: 'บัญชีถูกปิดใช้งาน',
  local_command: 'รันคำสั่งในเครื่อง',
}

const TIME = new Intl.DateTimeFormat('th-TH', { dateStyle: 'medium', timeStyle: 'medium' })

function describe({ detail }: AuditLog): string {
  if (typeof detail.reason === 'string') return REASONS[detail.reason] ?? detail.reason
  if ('to' in detail) return `${ROLE_NAMES[detail.from as Role]} เป็น ${ROLE_NAMES[detail.to as Role]}`
  if ('is_active' in detail) return detail.is_active ? 'เปิดใช้งาน' : 'ปิดใช้งาน'
  return ''
}

export function AuditLogs() {
  const [action, setAction] = useState('')
  const [offset, setOffset] = useState(0)
  const query = new URLSearchParams({ limit: String(LIMIT), offset: String(offset) })
  if (action) query.set('action', action)
  const { data, error, retry } = useApi<Page<AuditLog>>(`/audit-logs?${query}`)

  return (
    <>
      <h1>บันทึกการใช้งาน</h1>
      <div className="filter">
        <label htmlFor="action">เหตุการณ์</label>
        <select
          id="action"
          className="form-select"
          value={action}
          onChange={(event) => {
            setAction(event.target.value)
            setOffset(0)
          }}
        >
          <option value="">ทั้งหมด</option>
          {Object.entries(ACTIONS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </div>
      <section className="panel">
        {error ? (
          <ErrorState message={error} onRetry={retry} />
        ) : !data ? (
          <Loading />
        ) : data.items.length === 0 ? (
          <EmptyState icon="bi-journal-text">ไม่มีบันทึกที่ตรงกับตัวกรองนี้</EmptyState>
        ) : (
          <>
            <table className="table logs">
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
                {data.items.map((log) => (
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
            <nav className="pager" aria-label="เปลี่ยนหน้า">
              <span>
                {offset + 1}-{offset + data.items.length} จาก {data.total.toLocaleString('th-TH')}
              </span>
              <button type="button" className="btn btn-outline-primary btn-sm" disabled={offset === 0} onClick={() => setOffset(offset - LIMIT)}>
                ก่อนหน้า
              </button>
              <button type="button" className="btn btn-outline-primary btn-sm" disabled={offset + LIMIT >= data.total} onClick={() => setOffset(offset + LIMIT)}>
                ถัดไป
              </button>
            </nav>
          </>
        )}
      </section>
    </>
  )
}
