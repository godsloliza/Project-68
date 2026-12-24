import { useState } from 'react'
import { api, ApiError, type Schedule } from '../api'
import { dateTime, fromInput, nowInput, toInput } from '../time'
import { useToast } from '../toast'
import { Badge, PhaseBadge } from './Badge'
import { Field } from './Field'
import { FormDialog } from './FormDialog'
import { RowMenu } from './Menu'
import { EmptyState } from './States'

interface Props {
  assignmentId: number
  schedules: Schedule[]
  onChanged: () => void
}

const time = (value: string | null, missing: string) => (value ? dateTime(value) : missing)

export function Schedules({ assignmentId, schedules, onChanged }: Props) {
  const toast = useToast()
  const [editing, setEditing] = useState<Schedule | null>(null)
  const [removing, setRemoving] = useState<Schedule | null>(null)
  const path = `/assignments/${assignmentId}/schedules`
  const others = schedules.filter((item) => !item.opens_at && item.section_id !== editing?.section_id)

  async function save(values: Record<string, string>) {
    const body = {
      opens_at: fromInput(values.opens_at),
      due_at: fromInput(values.due_at),
      late_until: fromInput(values.late_until),
    }
    if (values.due_at && values.due_at <= values.opens_at) throw new ApiError(0, 'กำหนดส่งต้องอยู่หลังเวลาเปิด')
    if (values.late_until && !values.due_at) throw new ApiError(0, 'กรอกกำหนดส่งก่อน จึงจะรับส่งช้าได้')
    if (values.late_until && values.late_until <= values.due_at) throw new ApiError(0, 'เวลาปิดรับส่งช้าต้องอยู่หลังกำหนดส่ง')
    const targets = values.everyone ? [editing!, ...others] : [editing!]
    try {
      for (const target of targets) await api(`${path}/${target.section_id}`, { method: 'PUT', body })
      toast(`กำหนดเวลาแล้ว ${targets.length} กลุ่ม`)
    } finally {
      onChanged()
    }
  }

  if (schedules.length === 0) {
    return <EmptyState title="ยังไม่มีกลุ่มเรียนที่คุณดูแลในวิชานี้">เพิ่มกลุ่มเรียนในหน้ารายวิชาก่อน แล้วกลับมากำหนดเวลา</EmptyState>
  }
  return (
    <>
      <div className="sheet">
        <table className="rows">
          <thead>
            <tr>
              <th scope="col">กลุ่ม</th>
              <th scope="col">เปิดให้เห็นและส่ง</th>
              <th scope="col">กำหนดส่ง</th>
              <th scope="col">รับส่งช้าถึง</th>
              <th scope="col">สถานะ</th>
              <th scope="col"><span className="visually-hidden">จัดการ</span></th>
            </tr>
          </thead>
          <tbody>
            {schedules.map((item) => (
              <tr key={item.section_id}>
                <td data-label="กลุ่ม">กลุ่ม {item.section_name}<small>ภาคเรียน {item.term} นักศึกษา {item.student_count} คน</small></td>
                <td data-label="เปิดให้เห็นและส่ง">{time(item.opens_at, '-')}</td>
                <td data-label="กำหนดส่ง">{time(item.due_at, item.opens_at ? 'ไม่มีกำหนด' : '-')}</td>
                <td data-label="รับส่งช้าถึง">{time(item.late_until, item.opens_at ? 'ไม่รับส่งช้า' : '-')}</td>
                <td data-label="สถานะ">{item.phase ? <PhaseBadge phase={item.phase} /> : <Badge tone="warn" icon="bi-exclamation-circle">ยังไม่กำหนดเวลา</Badge>}</td>
                <td className="actions">
                  <div>
                    <button type="button" className="btn btn-quiet btn-sm" aria-label={`กำหนดเวลากลุ่ม ${item.section_name}`} onClick={() => setEditing(item)}>กำหนดเวลา</button>
                    {item.opens_at && (
                      <RowMenu label={`คำสั่งอื่นของกลุ่ม ${item.section_name}`}>
                        <button type="button" className="danger" onClick={() => setRemoving(item)}>ไม่มอบหมายให้กลุ่มนี้</button>
                      </RowMenu>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {editing && (
        <FormDialog title={`กำหนดเวลา กลุ่ม ${editing.section_name}`} submitLabel="บันทึกเวลา" onSubmit={save} onClose={() => setEditing(null)}>
          <p>ทุกเวลาเป็นเวลาไทย</p>
          <Field label="เปิดให้เห็นและส่ง" name="opens_at" type="datetime-local" defaultValue={editing.opens_at ? toInput(editing.opens_at) : nowInput()} required autoFocus />
          <Field label="กำหนดส่ง" help="เว้นว่างได้ถ้าไม่มีกำหนด" name="due_at" type="datetime-local" defaultValue={toInput(editing.due_at)} />
          <Field label="รับส่งช้าถึง" help="เว้นว่างถ้าไม่รับส่งช้า งานที่ส่งช้าถูกหักคะแนนตามที่ตั้งไว้ในรายละเอียดงาน" name="late_until" type="datetime-local" defaultValue={toInput(editing.late_until)} />
          {others.length > 0 && (
            <label className="d-flex gap-2 align-items-baseline">
              <input type="checkbox" name="everyone" value="yes" /> ใช้เวลาเดียวกันกับอีก {others.length} กลุ่มที่ยังไม่กำหนดเวลา
            </label>
          )}
        </FormDialog>
      )}
      {removing && (
        <FormDialog
          title={`ไม่มอบหมายให้กลุ่ม ${removing.section_name}?`}
          submitLabel="ไม่มอบหมาย"
          danger
          onSubmit={() => api(`${path}/${removing.section_id}`, { method: 'DELETE' }).then(() => { toast('เอางานออกจากกลุ่มแล้ว'); onChanged() })}
          onClose={() => setRemoving(null)}
        >
          <p>นักศึกษาในกลุ่มนี้จะไม่เห็นงานอีก ทำได้เฉพาะเมื่อยังไม่มีใครส่ง</p>
        </FormDialog>
      )}
    </>
  )
}
