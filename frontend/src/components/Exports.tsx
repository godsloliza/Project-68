import { useState } from 'react'
import { toast } from '../alerts'
import { api, apiFile, errorText } from '../api'
import { download } from '../download'
import type { ExportFile } from '../report'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'
import { JudgeOffline } from './CheckView'

const NAMES = { xlsx: 'Excel', pdf: 'PDF' }
const making = (item: ExportFile) => item.status === 'queued' || item.status === 'running'

/** ไม่ระบุงานคือผลของนักศึกษาเอง */
export function Exports({ assignmentId, sectionId }: { assignmentId?: number; sectionId?: number }) {
  const { data = [], reload } = useApi<ExportFile[]>('/reports/exports')
  const [busy, setBusy] = useState(false)
  const waiting = data.some(making)
  usePoll(waiting, reload)

  async function create(format: 'xlsx' | 'pdf') {
    setBusy(true)
    try {
      await api('/reports/exports', { method: 'POST', body: { format, assignment_id: assignmentId ?? null, section_id: sectionId ?? null } })
      toast(`กำลังสร้างไฟล์ ${NAMES[format]} เสร็จแล้วกดดาวน์โหลดได้ที่นี่`)
    } catch (problem) {
      toast(errorText(problem), 'error')
    }
    setBusy(false)
    reload()
  }

  async function save(item: ExportFile) {
    try {
      const name = [item.title, item.section_name && `กลุ่ม ${item.section_name}`].filter(Boolean).join(' ').replace(/[\\/:*?"<>|]+/g, ' ')
      download(await apiFile(`/reports/exports/${item.id}/download`), `${name}.${item.format}`)
    } catch (problem) {
      toast(errorText(problem), 'error')
      reload()
    }
  }

  return (
    <section className="panel">
      <h2>ไฟล์รายงาน</h2>
      <div className="buttons">
        <button type="button" className="btn btn-primary" disabled={busy} onClick={() => create('xlsx')}><i className="bi bi-file-earmark-spreadsheet" aria-hidden="true" />สร้าง Excel</button>
        <button type="button" className="btn btn-quiet" disabled={busy} onClick={() => create('pdf')}><i className="bi bi-file-earmark-pdf" aria-hidden="true" />สร้าง PDF</button>
      </div>
      {waiting && <div className="mt-3"><JudgeOffline /></div>}
      {data.length > 0 && (
        <ul className="files" aria-label="ไฟล์ที่ขอล่าสุด">
          {data.map((item) => (
            <li key={item.id}>
              <span>
                <b>{item.title}</b>
                <small>{NAMES[item.format]}{item.section_name && ` กลุ่ม ${item.section_name}`} {dateTime(item.created_at)}</small>
                {item.status === 'done' && item.expires_at && <small>ลบอัตโนมัติ {dateTime(item.expires_at)}</small>}
              </span>
              {item.status === 'done' ? <button type="button" className="btn btn-quiet btn-sm" onClick={() => save(item)}>ดาวน์โหลด<span className="visually-hidden"> {NAMES[item.format]} {item.title}</span></button>
                : <small role={making(item) ? 'status' : undefined}>{making(item) ? 'กำลังสร้าง' : item.status === 'expired' ? 'หมดอายุแล้ว' : 'สร้างไม่สำเร็จ'}</small>}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
