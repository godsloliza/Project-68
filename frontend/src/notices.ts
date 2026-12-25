import { api } from './api'
import { LANGUAGES } from './languages'
import { NOTICES_READ, type Notice } from './report'
import { dateTime } from './time'

/** ลิงก์สร้างจากชนิดและเลขเท่านั้น จึงไปได้เฉพาะหน้าในระบบ */
export function view({ kind, target_id: id, data }: Notice): { title: string; detail: string; icon: string; to: string } {
  const language = data.language ? ` ${LANGUAGES[data.language].name}` : ''
  switch (kind) {
    case 'result':
      return { title: 'ผลตรวจออกแล้ว', detail: `${data.assignment} ครั้งที่ ${data.attempt}`, icon: 'bi-clipboard-check', to: `/submissions/${id}` }
    case 'grade':
      return { title: 'อาจารย์แก้คะแนนหรือความเห็น', detail: `${data.assignment} ครั้งที่ ${data.attempt}`, icon: 'bi-chat-left-text', to: `/submissions/${id}` }
    case 'deadline':
      return { title: 'ใกล้กำหนดส่งแล้ว', detail: `${data.assignment}${data.due_at ? ` ส่งภายใน ${dateTime(data.due_at)}` : ''}`, icon: 'bi-alarm', to: `/assignments/${id}` }
    case 'similarity':
      return { title: data.failed ? 'วิเคราะห์ความคล้ายไม่สำเร็จ' : 'วิเคราะห์ความคล้ายเสร็จแล้ว', detail: `${data.assignment}${language}`, icon: 'bi-files', to: `/similarity/${id}` }
    default:
      return { title: 'มีงานใหม่', detail: `${data.assignment} วิชา ${data.course}`, icon: 'bi-file-earmark-plus', to: `/assignments/${id}` }
  }
}

/** ไม่ระบุเลขคืออ่านทั้งหมด อ่านไม่สำเร็จไม่ต้องรบกวนผู้ใช้ เพราะรายการจะยังค้างให้เห็น */
export async function markRead(id?: number) {
  await api(id ? `/notifications/${id}/read` : '/notifications/read', { method: 'POST' }).catch(() => undefined)
  window.dispatchEvent(new Event(NOTICES_READ))
}
