import { useState } from 'react'
import { useParams } from 'react-router'
import type { Page, Submission, SubmissionDetail as Detail } from '../api'
import { useUser } from '../auth'
import { LateBadge, ResultBadge } from '../components/Badge'
import { Code } from '../components/LazyCode'
import { PageHeader } from '../components/PageHeader'
import { ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { extension, fileSize, LANGUAGES } from '../languages'
import { dateTimeSeconds } from '../time'
import { useApi } from '../useApi'

export function SubmissionDetail() {
  const { id } = useParams()
  const { data, error, status, retry } = useApi<Detail>(`/submissions/${id}`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return <View key={data.id} submission={data} />
}

function View({ submission }: { submission: Detail }) {
  const student = useUser().role === 'student'
  const [fileId, setFileId] = useState(() => (submission.files.find((file) => isCode(file.path, submission)) ?? submission.files[0]).id)
  const file = submission.files.find((item) => item.id === fileId)!
  const history = useApi<Page<Submission>>(
    `/submissions?assignment_id=${submission.assignment_id}&user_id=${submission.student.id}&limit=50`,
  )
  const base = `/api/submissions/${submission.id}`

  return (
    <>
      <PageHeader
        title={`การส่งครั้งที่ ${submission.attempt}`}
        badge={<><ResultBadge status={submission.status} />{submission.is_late && <LateBadge />}</>}
        description={student ? submission.assignment_title : `${submission.student.full_name} ${submission.student.student_code ?? submission.student.email}`}
        crumbs={[{ to: '/assignments', label: 'งาน' }, { to: `/assignments/${submission.assignment_id}`, label: submission.assignment_title }]}
        actions={<a className="btn btn-quiet" href={`${base}/download`} download>ดาวน์โหลดทั้งหมด</a>}
      />
      {submission.status === 'queued' && (
        <div className="note mb-4">
          <p><b>ระบบได้รับโค้ดแล้วและจัดเข้าคิวรอตรวจ</b> ระบบตรวจอัตโนมัติยังไม่เปิดใช้งาน จึงยังไม่มีผลหรือคะแนน</p>
        </div>
      )}
      <div className="split">
        <section className="block">
          {submission.files.length > 1 && (
            <div className="file-tabs" role="group" aria-label="ไฟล์ที่ส่ง">
              {submission.files.map((item) => (
                <button key={item.id} type="button" aria-pressed={item.id === fileId} onClick={() => setFileId(item.id)}>{item.path}</button>
              ))}
            </div>
          )}
          <div className="code-box">
            <div className="bar">
              <span>{file.path}</span>
              <a href={`${base}/files/${file.id}/download`} download>ดาวน์โหลดไฟล์นี้</a>
            </div>
            <Source key={file.id} submission={submission} file={file} />
          </div>
        </section>
        <div>
          <section className="panel">
            <h2>ข้อมูลการส่ง</h2>
            <dl className="facts">
              <dt>เวลา</dt><dd>{dateTimeSeconds(submission.submitted_at)}</dd>
              <dt>ภาษา</dt><dd>{LANGUAGES[submission.language].name}</dd>
              {submission.section_name && <><dt>กลุ่ม</dt><dd>{submission.section_name}</dd></>}
              {submission.is_late && <><dt>ส่งช้า</dt><dd>หัก {submission.late_penalty_percent}%</dd></>}
              <dt>คะแนน</dt><dd>{submission.score === null ? 'ยังไม่ได้ตรวจ' : `${submission.score} จาก ${submission.max_score}`}</dd>
              <dt>ไฟล์</dt><dd>{submission.files.length} ไฟล์ {fileSize(submission.files.reduce((sum, item) => sum + item.size, 0))}</dd>
            </dl>
          </section>
          <section className="block">
            <h2 className="mb-3">ส่งทั้งหมด{history.data && ` ${history.data.total} ครั้ง`}</h2>
            {history.error ? <ErrorState message={history.error} onRetry={history.retry} /> : !history.data ? <Loading lines={3} /> : <SubmissionLedger items={history.data.items} sameAssignment current={submission.id} />}
          </section>
        </div>
      </div>
    </>
  )
}

const isCode = (path: string, submission: Detail) => {
  const { code, headers } = LANGUAGES[submission.language]
  return [...code, ...headers].includes(extension(path))
}

function Source({ submission, file }: { submission: Detail; file: Detail['files'][number] }) {
  const { data, error, retry } = useApi<{ content: string; truncated: boolean }>(`/submissions/${submission.id}/files/${file.id}`)
  if (error) return <ErrorState message={error} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return (
    <>
      {data.truncated && <div className="note warn"><p>ไฟล์ยาวมาก แสดงเฉพาะ 512 KB แรก ดาวน์โหลดเพื่อดูทั้งหมด</p></div>}
      <Code label={`โค้ดในไฟล์ ${file.path}`} value={data.content} language={isCode(file.path, submission) ? submission.language : undefined} />
    </>
  )
}
