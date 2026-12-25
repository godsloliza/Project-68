import { Link } from 'react-router'
import type { Assignment } from '../api'
import { dateTime } from '../time'
import { StatusBadge } from './Badge'
import { OpenRow } from './OpenRow'
import { courseTitle } from '../course'

export function Progress({ done, total }: { done: number; total: number }) {
  return (
    <div className="meter">
      <span>ส่งแล้ว {done} จาก {total} คน</span>
      <progress max={Math.max(total, 1)} value={done} aria-label={`ส่งแล้ว ${done} จาก ${total} คน`} />
    </div>
  )
}

/** ตารางงานในมุมของผู้สอน */
export function AssignmentTable({ items }: { items: Assignment[] }) {
  return (
    <div className="sheet">
      <table className="rows">
        <thead>
          <tr>
            <th scope="col">งาน</th>
            <th scope="col">สถานะ</th>
            <th scope="col">กำหนดส่งกลุ่มสุดท้าย</th>
            <th scope="col">การส่ง</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <OpenRow key={item.id} to={`/assignments/${item.id}`}>
              <td data-label="งาน">
                <Link to={`/assignments/${item.id}`}>{item.title}</Link>
                <small>{courseTitle(item.course_code, item.course_name)}</small>
              </td>
              <td data-label="สถานะ">
                <StatusBadge status={item.status} />
                {item.unscheduled_sections > 0 && item.status !== 'closed' && <small>ยังไม่กำหนดเวลา {item.unscheduled_sections} กลุ่ม</small>}
              </td>
              <td data-label="กำหนดส่งกลุ่มสุดท้าย">{item.due_at ? dateTime(item.due_at) : item.opens_at ? 'ไม่มีกำหนดส่ง' : '-'}</td>
              <td data-label="การส่ง">{item.status === 'draft' ? '-' : <Progress done={item.submitted_count} total={item.student_count} />}</td>
            </OpenRow>
          ))}
        </tbody>
      </table>
    </div>
  )
}
