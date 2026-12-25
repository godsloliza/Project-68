import { useState, type FormEvent } from 'react'
import { toast } from '../alerts'
import { api, errorText } from '../api'
import { Field } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { ErrorState, Loading } from '../components/States'
import type { Settings } from '../report'
import { useApi } from '../useApi'

export function SystemSettings() {
  const { data, error, status, retry } = useApi<Settings>('/settings')
  return (
    <>
      <PageHeader title="ตั้งค่าระบบ" description="ทุกค่ามีผลทันทีหลังบันทึก และบันทึกไว้ในบันทึกการใช้งาน" />
      {error ? <ErrorState message={error} status={status} onRetry={retry} /> : !data ? <Loading lines={6} /> : <Form values={data} />}
    </>
  )
}

function Form({ values }: { values: Settings }) {
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const number = (name: keyof Settings) => Number(form.get(name))
    setBusy(true)
    setError(undefined)
    try {
      await api('/settings', { method: 'PUT', body: {
        submit_limit: number('submit_limit'), reminder_hours: number('reminder_hours'),
        auto_similarity: form.has('auto_similarity'), export_days: number('export_days'),
      } satisfies Settings })
      toast('บันทึกการตั้งค่าแล้ว')
    } catch (problem) {
      setError(errorText(problem))
    }
    setBusy(false)
  }

  return (
    <form className="panel narrow" onSubmit={submit}>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <Field label="ส่งโค้ดได้ไม่เกินกี่ครั้งใน 15 นาที (ต่อคน)" name="submit_limit" type="number" min={5} max={300} required defaultValue={values.submit_limit} help="กันการส่งถี่จนคิวตรวจของคนอื่นช้า รวมการทดลองรันเฉลยของอาจารย์" />
      <Field label="เตือนก่อนถึงกำหนดส่งกี่ชั่วโมง" name="reminder_hours" type="number" min={1} max={168} required defaultValue={values.reminder_hours} help="เตือนเฉพาะนักศึกษาที่ยังไม่ส่ง" />
      <Field label="เก็บไฟล์รายงานไว้กี่วัน" name="export_days" type="number" min={1} max={60} required defaultValue={values.export_days} help="มีผลกับไฟล์ที่สร้างหลังจากนี้ ข้อมูลคะแนนไม่ถูกลบ" />
      <div className="form-check mb-4">
        <input className="form-check-input" type="checkbox" id="auto" name="auto_similarity" defaultChecked={values.auto_similarity} />
        <label className="form-check-label" htmlFor="auto">วิเคราะห์ความคล้ายเองหนึ่งครั้งหลังงานปิดรับครบทุกกลุ่ม</label>
      </div>
      <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'กำลังบันทึก' : 'บันทึก'}</button>
    </form>
  )
}
