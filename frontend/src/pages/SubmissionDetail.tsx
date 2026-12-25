import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, ApiError, type Issue, type Page, type Submission, type SubmissionDetail as Detail } from '../api'
import { useUser } from '../auth'
import { AiPanel } from '../components/AiCheck'
import { Advice } from '../components/Advice'
import { Breakdown } from '../components/Breakdown'
import { LateBadge, ResultBadge } from '../components/Badge'
import { CheckProgress, CheckResults } from '../components/CheckView'
import { Area, Field } from '../components/Field'
import { FormDialog } from '../components/FormDialog'
import { Gauge } from '../components/Gauge'
import { Code } from '../components/LazyCode'
import { Count } from '../components/Motion'
import { PageHeader } from '../components/PageHeader'
import { ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { isPending, points } from '../judging'
import { extension, fileSize, LANGUAGES } from '../languages'
import { celebrate } from '../motion'
import { dateTimeSeconds } from '../time'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'

export function SubmissionDetail() {
  const { id } = useParams()
  const { data, error, status, retry, reload } = useApi<Detail>(`/submissions/${id}`)
  usePoll(!!data && (isPending(data) || ['queued', 'running'].includes(data.analysis?.status ?? '')), reload)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return <View key={data.id} submission={data} reload={reload} />
}

function View({ submission, reload }: { submission: Detail; reload: () => void }) {
  const student = useUser().role === 'student'
  const [fileId, setFileId] = useState(() => (submission.files.find((file) => isCode(file.path, submission)) ?? submission.files[0]).id)
  const [target, setTarget] = useState<Issue | null>(null)
  const file = submission.files.find((item) => item.id === fileId)!
  const history = useApi<Page<Submission>>(
    `/submissions?assignment_id=${submission.assignment_id}&user_id=${submission.student.id}&limit=50`,
  )
  const reloadHistory = history.reload
  useEffect(reloadHistory, [submission.status, submission.score, reloadHistory])
  const base = `/api/submissions/${submission.id}`
  const waiting = submission.status === 'queued'
  const check = submission.check
  const waited = useRef(false)
  useEffect(() => {
    if (student && waited.current && submission.status === 'accepted') celebrate(submission.id)
    waited.current = submission.status === 'queued'
  }, [student, submission.id, submission.status])

  return (
    <>
      <PageHeader
        title={`การส่งครั้งที่ ${submission.attempt}`}
        badge={<><ResultBadge status={submission.status} />{submission.is_late && <LateBadge />}</>}
        description={student ? submission.assignment_title : <><Link to={`/students/${submission.student.id}`}>{submission.student.full_name}</Link> {submission.student.student_code ?? submission.student.email}</>}
        crumbs={[{ to: '/assignments', label: 'งาน' }, { to: `/assignments/${submission.assignment_id}`, label: submission.assignment_title }]}
        actions={<a className="btn btn-quiet" href={`${base}/download`} download>ดาวน์โหลดทั้งหมด</a>}
      />
      {waiting && <CheckProgress check={check} language={submission.language} />}
      {submission.status === 'system_error' && (
        <div className="note warn mb-4"><p><b>ระบบตรวจงานนี้ไม่สำเร็จ</b> ไม่ใช่ความผิดของโค้ดและไม่มีการให้ 0 คะแนน {student ? 'แจ้งอาจารย์ให้สั่งตรวจซ้ำได้' : 'กดตรวจซ้ำเพื่อลองใหม่'}</p></div>
      )}
      {!waiting && submission.outdated && (
        <div className="note warn mb-4"><p><b>ผลนี้มาจากเกณฑ์เดิม</b> อาจารย์แก้ชุดทดสอบ เกณฑ์คะแนน หรือขีดจำกัดหลังจากตรวจ {student ? 'คะแนนอาจเปลี่ยนเมื่อตรวจซ้ำ' : 'กดตรวจซ้ำเพื่อใช้เกณฑ์ปัจจุบัน'}</p></div>
      )}
      <div className="split score-first">
        <div>
          {!waiting && submission.breakdown && <Breakdown data={submission.breakdown} />}
          {check && (check.results.length > 0 || check.compile_output) && <CheckResults check={check} />}
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">โค้ดที่ส่ง</h2>
            {submission.files.length > 1 && (
              <div className="file-tabs" role="group" aria-label="ไฟล์ที่ส่ง">
                {submission.files.map((item) => (
                  <button key={item.id} type="button" aria-pressed={item.id === fileId} onClick={() => { setFileId(item.id); setTarget(null) }}>{item.path}</button>
                ))}
              </div>
            )}
            <div className="code-box">
              <div className="bar">
                <span>{file.path}</span>
                <a href={`${base}/files/${file.id}/download`} download>ดาวน์โหลดไฟล์นี้</a>
              </div>
              <Source key={file.id} submission={submission} file={file} target={target} />
            </div>
          </section>
          {submission.analysis && (
            <Advice
              analysis={submission.analysis}
              counted={submission.breakdown?.components.some((item) => item.key === 'quality')}
              onOpen={(issue) => {
                setFileId(submission.files.find((item) => item.path === issue.path)?.id ?? fileId)
                setTarget({ ...issue })
              }}
            />
          )}
        </div>
        <div>
          <Score submission={submission} student={student} reload={reload} />
          <section className="panel" data-aos="fade-up">
            <h2>ข้อมูลการส่ง</h2>
            <dl className="facts">
              <dt>เวลา</dt><dd>{dateTimeSeconds(submission.submitted_at)}</dd>
              <dt>ภาษา</dt><dd>{LANGUAGES[submission.language].name}</dd>
              {submission.section_name && <><dt>กลุ่ม</dt><dd>{submission.section_name}</dd></>}
              {submission.is_late && <><dt>ส่งช้า</dt><dd>หัก {submission.late_penalty_percent}%</dd></>}
              {check?.finished_at && <><dt>ตรวจเมื่อ</dt><dd>{dateTimeSeconds(check.finished_at)}</dd></>}
              <dt>ไฟล์</dt><dd>{submission.files.length} ไฟล์ {fileSize(submission.files.reduce((sum, item) => sum + item.size, 0))}</dd>
            </dl>
          </section>
          {!student && !waiting && <AiPanel submissionId={submission.id} assignmentId={submission.assignment_id} language={submission.language} />}
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">ส่งทั้งหมด{history.data && ` ${history.data.total} ครั้ง`}</h2>
            {history.error ? <ErrorState message={history.error} onRetry={history.retry} /> : !history.data ? <Loading lines={3} /> : <SubmissionLedger items={history.data.items} sameAssignment current={submission.id} />}
          </section>
        </div>
      </div>
    </>
  )
}

function Score({ submission, student, reload }: { submission: Detail; student: boolean; reload: () => void }) {
  const [grading, setGrading] = useState(false)
  const { score, auto_score: auto, max_score: max, is_overridden: overridden } = submission
  const path = `/submissions/${submission.id}`

  async function grade(values: Record<string, string>) {
    const own = values.score.trim()
    if (own && !values.reason.trim()) throw new ApiError(0, 'กรอกเหตุผลที่แก้คะแนน')
    await api(`${path}/grade`, { method: 'PUT', body: { score: own ? own : null, reason: own ? values.reason : '', feedback: values.feedback } })
    toast('บันทึกคะแนนและความเห็นแล้ว')
    reload()
  }

  const recheck = () => confirm({
    title: 'ตรวจการส่งนี้ซ้ำ?',
    text: `ใช้ชุดทดสอบ เกณฑ์คะแนน และขีดจำกัดปัจจุบัน${overridden ? ' คะแนนที่อาจารย์แก้ไว้จะไม่เปลี่ยน' : ''}`,
    action: 'ตรวจซ้ำ',
    run: async () => {
      await api(`${path}/recheck`, { method: 'POST' })
      toast('ส่งเข้าคิวตรวจซ้ำแล้ว')
      reload()
    },
  })

  return (
    <section className="panel score-panel" data-aos="fade-up">
      <h2>คะแนน</h2>
      {score === null ? <p className="mb-0">ยังไม่มีคะแนน</p> : (
        <Gauge part={max ? score / max : 0}>
          <p className="score"><b><Count value={score} format={points} /></b> จาก {max}</p>
        </Gauge>
      )}
      {overridden && (
        <dl className="facts mt-3">
          <dt>คะแนนอัตโนมัติ</dt><dd>{auto === null ? 'ไม่มี' : points(auto)}</dd>
          <dt>อาจารย์แก้เพราะ</dt><dd className="plain-text">{submission.override_reason}</dd>
        </dl>
      )}
      {submission.is_late && !overridden && !!score && !submission.breakdown && <p className="mt-2 mb-0">หักส่งช้า {submission.late_penalty_percent}% แล้ว</p>}
      {submission.feedback && <><h3 className="mt-4">ความเห็นจากอาจารย์</h3><p className="plain-text mb-0">{submission.feedback}</p></>}
      {!student && (
        <div className="buttons mt-4">
          <button type="button" className="btn btn-quiet btn-sm" onClick={() => setGrading(true)}>แก้คะแนนและความเห็น</button>
          <button type="button" className="btn btn-quiet btn-sm" onClick={recheck}>ตรวจซ้ำ</button>
        </div>
      )}
      {grading && (
        <FormDialog title="แก้คะแนนและความเห็น" submitLabel="บันทึก" onSubmit={grade} onClose={() => setGrading(false)}>
          <Field label={`คะแนนที่ให้ (เต็ม ${max})`} help={`เว้นว่างเพื่อใช้คะแนนอัตโนมัติ${auto === null ? '' : ` ${points(auto)}`} คะแนนที่กรอกจะไม่ถูกหักส่งช้าอีก`} name="score" type="number" min={0} max={max} step={0.01} defaultValue={overridden ? score! : ''} />
          <Area label="เหตุผลที่แก้คะแนน" help="นักศึกษาเห็นข้อความนี้" name="reason" rows={2} maxLength={5000} defaultValue={submission.override_reason} />
          <Area label="ความเห็นถึงนักศึกษา" name="feedback" rows={4} maxLength={5000} defaultValue={submission.feedback} />
        </FormDialog>
      )}
    </section>
  )
}

const isCode = (path: string, submission: Detail) => {
  const { code, headers } = LANGUAGES[submission.language]
  return [...code, ...headers].includes(extension(path))
}

function Source({ submission, file, target }: { submission: Detail; file: Detail['files'][number]; target: Issue | null }) {
  const { data, error, retry } = useApi<{ content: string; truncated: boolean }>(`/submissions/${submission.id}/files/${file.id}`)
  if (error) return <ErrorState message={error} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return (
    <>
      {data.truncated && <div className="note warn"><p>ไฟล์ยาวมาก แสดงเฉพาะ 512 KB แรก ดาวน์โหลดเพื่อดูทั้งหมด</p></div>}
      <Code label={`โค้ดในไฟล์ ${file.path}`} value={data.content} language={isCode(file.path, submission) ? submission.language : undefined} target={target} />
    </>
  )
}
