import { useState } from 'react'
import type { AuditLog } from '../api'
import { ACTIONS, actionName, describe } from '../auditText'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { EmptyState } from '../components/States'
import { dateTimeSeconds } from '../time'

export function AuditLogs() {
  const [action, setAction] = useState('')
  const path = action ? `/audit-logs?action=${action}` : '/audit-logs'

  return (
    <>
      <PageHeader title="บันทึกการใช้งาน" description="เหตุการณ์สำคัญทั้งหมด เรียงจากล่าสุด แก้ไขหรือลบจากหน้าเว็บไม่ได้" />
      <FilterBar applied={[action && { label: actionName(action), clear: () => setAction('') }]}>
        <label htmlFor="action">เหตุการณ์</label>
        <select id="action" className="form-select" value={action} onChange={(event) => setAction(event.target.value)}>
          <option value="">ทั้งหมด</option>
          {Object.entries(ACTIONS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </FilterBar>
      <PagedList<AuditLog> key={path} path={path} unit="เหตุการณ์" empty={<EmptyState art="search" title="ไม่มีบันทึกที่ตรงกับตัวกรองนี้" />}>
          {(logs) => (
            <div className="sheet"><table className="rows">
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
                    <td className="fit" data-label="เวลา">{dateTimeSeconds(log.created_at)}</td>
                    <td data-label="เหตุการณ์">
                      {actionName(log.action)}
                      <small>{describe(log)}</small>
                    </td>
                    <td className="fit" data-label="ผู้ทำรายการ">{log.actor?.email ?? '-'}</td>
                    <td className="fit" data-label="บัญชีที่เกี่ยวข้อง">{log.target_user?.email ?? '-'}</td>
                    <td className="fit" data-label="IP">{log.ip_address ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
        </PagedList>
    </>
  )
}
