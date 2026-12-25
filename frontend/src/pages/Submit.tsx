import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { toast } from '../alerts'
import { api, type Assignment, type Language, type Submission } from '../api'
import { useUser } from '../auth'
import { FormDialog } from '../components/FormDialog'
import { PageHeader } from '../components/PageHeader'
import { SourceInput } from '../components/SourceInput'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { limits } from '../judging'
import { fileSize, LANGUAGES } from '../languages'
import { dateTime, timeLeft } from '../time'
import { useApi } from '../useApi'
import { useNow } from '../useNow'

export function Submit() {
  const { id } = useParams()
  const { data, error, status, retry } = useApi<Assignment>(`/assignments/${id}`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  const crumbs = [{ to: '/assignments', label: 'งาน' }, { to: `/assignments/${id}`, label: data.title }]
  const full = data.max_attempts !== null && data.attempts >= data.max_attempts
  if (full || (data.phase !== 'open' && data.phase !== 'late')) {
    return (
      <>
        <PageHeader title="ส่งโค้ด" crumbs={crumbs} />
        <EmptyState art="done" title={full ? 'ส่งครบจำนวนครั้งแล้ว' : 'งานนี้ปิดรับแล้ว'}>ยังเปิดดูโจทย์และโค้ดที่ส่งไปแล้วได้จากหน้างาน</EmptyState>
      </>
    )
  }
  return <SubmitForm assignment={data} crumbs={crumbs} />
}

function SubmitForm({ assignment, crumbs }: { assignment: Assignment; crumbs: { to: string; label: string }[] }) {
  const user = useUser()
  const navigate = useNavigate()
  const now = useNow()
  // ล้างเมื่อส่งหรือออกจากระบบ
  const draftKey = `oj:draft:${user.id}:${assignment.id}`
  const [ready, setReady] = useState<{ language: Language; files: File[] } | null>(null)
  const deadline = assignment.phase === 'late' ? assignment.late_until : assignment.due_at

  async function send({ language, files }: { language: Language; files: File[] }) {
    const body = new FormData()
    body.set('language', language)
    for (const file of files) body.append('files', file)
    const made = await api<Submission>(`/assignments/${assignment.id}/submissions`, { method: 'POST', body })
    sessionStorage.removeItem(draftKey)
    toast(`ได้รับการส่งครั้งที่ ${made.attempt} แล้ว`)
    navigate(`/submissions/${made.id}`)
  }

  return (
    <>
      <PageHeader title="ส่งโค้ด" crumbs={crumbs} description={<>{assignment.title} {deadline && timeLeft(deadline, now)}</>} />
      {assignment.phase === 'late' && (
        <div className="note warn mb-4"><p>เลยกำหนดส่งแล้ว ส่งตอนนี้นับว่าช้าและหักคะแนน {assignment.late_penalty_percent}% รับถึง {dateTime(assignment.late_until!)}</p></div>
      )}
      <div className="split">
        <section className="panel" data-aos="fade-up"><SourceInput
          languages={assignment.allowed_languages}
          draftKey={draftKey}
          submitLabel="ตรวจรายการก่อนส่ง"
          onReady={(language, files) => setReady({ language, files })}
        /></section>
        <section className="panel" data-aos="fade-up">
          <h2>ก่อนส่ง</h2>
          <dl className="facts">
            <dt>กำหนดส่ง</dt><dd>{deadline ? dateTime(deadline) : 'ไม่มีกำหนด'}</dd>
            <dt>ส่งไปแล้ว</dt><dd>{assignment.attempts}{assignment.max_attempts ? ` จาก ${assignment.max_attempts}` : ''} ครั้ง</dd>
            <dt>คะแนนเต็ม</dt><dd>{assignment.max_score}</dd>
            <dt>ขีดจำกัดการรัน</dt><dd>{limits(assignment)}</dd>
          </dl>
          <p className="mt-4 mb-0">ระบบนับคะแนนจากครั้งล่าสุด</p>
        </section>
      </div>
      {ready && (
        <FormDialog title={`ส่งครั้งที่ ${assignment.attempts + 1}?`} submitLabel="ส่งโค้ด" onSubmit={() => send(ready)} onClose={() => setReady(null)}>
          <dl className="facts">
            <dt>งาน</dt><dd>{assignment.title}</dd>
            <dt>ภาษา</dt><dd>{LANGUAGES[ready.language].name}</dd>
          </dl>
          <ul className="file-list">
            {ready.files.map((file) => <li key={file.name}><span className="name">{file.name}</span><span className="size">{fileSize(file.size)}</span></li>)}
          </ul>
          {assignment.attempts > 0 && <p className="mt-3 mb-0">ระบบจะนับครั้งนี้แทนครั้งก่อน</p>}
        </FormDialog>
      )}
    </>
  )
}
