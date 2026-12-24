import { useEffect, useState } from 'react'
import { api, type Judging } from '../api'
import { useToast } from '../toast'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'
import { JudgeOffline } from './CheckView'
import { FormDialog } from './FormDialog'

interface Props {
  assignmentId: number
  /** อยู่ในหน้าแก้ไข จึงเตือนล่วงหน้าว่าการแก้มีผลต่อคะแนนที่ตรวจแล้ว */
  editing?: boolean
  /** เปลี่ยนค่าเมื่อข้อมูลของงานเปลี่ยน เพื่อนับใหม่ */
  version?: unknown
  onRecheck?: () => void
}

/** สถานะการตรวจของการส่งครั้งล่าสุดทุกคน และปุ่มตรวจซ้ำทั้งหมด */
export function JudgingBar({ assignmentId, editing, version, onRecheck }: Props) {
  const toast = useToast()
  const [asking, setAsking] = useState(false)
  const { data, reload } = useApi<Judging>(`/assignments/${assignmentId}/judging`)
  useEffect(reload, [version, reload])
  usePoll(!!data?.waiting, reload)
  if (!data?.latest) return null
  const checkable = data.latest - data.unsupported

  async function recheck() {
    const { count } = await api<{ count: number }>(`/assignments/${assignmentId}/recheck`, { method: 'POST' })
    toast(`ส่งเข้าคิวตรวจซ้ำแล้ว ${count} คน`)
    reload()
    onRecheck?.()
  }

  const button = checkable > 0 && <button type="button" className="btn btn-quiet btn-sm" onClick={() => setAsking(true)}>ตรวจซ้ำทั้งหมด</button>
  return (
    <>
      {data.waiting > 0 && <JudgeOffline />}
      {data.outdated > 0 ? (
        <div className="note warn mb-4 with-action">
          <p><b>ผลของ {data.outdated} คนไม่ล่าสุด</b> มีการแก้ test case คะแนนเต็ม หรือขีดจำกัดหลังจากตรวจไปแล้ว</p>
          {button}
        </div>
      ) : editing ? (
        <div className="note warn mb-4"><p><b>มีผู้ส่งงานนี้แล้ว {data.latest} คน</b> ถ้าแก้ test case คะแนนเต็ม หรือขีดจำกัด คะแนนเดิมจะไม่เปลี่ยนจนกว่าคุณจะสั่งตรวจซ้ำ</p></div>
      ) : (
        <div className="judging mb-4">
          <p role="status">{summary(data)}</p>
          {button}
        </div>
      )}
      {asking && (
        <FormDialog title="ตรวจซ้ำทั้งหมด?" submitLabel="ตรวจซ้ำ" onSubmit={recheck} onClose={() => setAsking(false)}>
          <p>ตรวจการส่งครั้งล่าสุดของนักศึกษา {checkable} คนในกลุ่มที่คุณดูแลด้วย test case ปัจจุบัน คะแนนที่ผู้สอนแก้ไว้จะไม่เปลี่ยน</p>
        </FormDialog>
      )}
    </>
  )
}

function summary({ latest, waiting, failed, unsupported }: Judging): string {
  const parts = [`ตรวจแล้ว ${latest - waiting - failed - unsupported} จาก ${latest} คน`]
  if (waiting) parts.push(`รอตรวจ ${waiting} คน`)
  if (failed) parts.push(`ระบบขัดข้อง ${failed} คน`)
  if (unsupported) parts.push(`ยังไม่มีตัวตรวจของภาษา ${unsupported} คน`)
  return parts.join(' ')
}
