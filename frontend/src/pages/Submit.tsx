import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { api, type Assignment, type Language, type Submission } from '../api'
import { useUser } from '../auth'
import { FileDrop } from '../components/FileDrop'
import { FormDialog } from '../components/FormDialog'
import { Code } from '../components/LazyCode'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { extension, EXTRAS, fileSize, languageOf, LANGUAGES } from '../languages'
import { dateTime, timeLeft } from '../time'
import { useToast } from '../toast'
import { useApi } from '../useApi'
import { useNow } from '../useNow'

const MAX_UPLOAD = 10 * 1024 * 1024
const MAX_FILES = 100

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
        <EmptyState title={full ? 'ส่งครบจำนวนครั้งแล้ว' : 'งานนี้ปิดรับแล้ว'}>ยังเปิดดูโจทย์และโค้ดที่ส่งไปแล้วได้จากหน้างาน</EmptyState>
      </>
    )
  }
  return <SubmitForm assignment={data} crumbs={crumbs} />
}

/** ตรวจเบื้องต้นให้รู้ผลทันที เซิร์ฟเวอร์ตรวจซ้ำทั้งหมด */
function check(files: File[], language: Language): string | null {
  if (files.length === 0) return 'เลือกไฟล์หรือเขียนโค้ดก่อนส่ง'
  if (files.length > MAX_FILES) return `ส่งได้ไม่เกิน ${MAX_FILES} ไฟล์`
  if (files.reduce((sum, file) => sum + file.size, 0) > MAX_UPLOAD) return 'ไฟล์รวมกันใหญ่เกิน 10 MB'
  const zips = files.filter((file) => extension(file.name) === '.zip')
  if (zips.length > 0) return files.length > 1 ? 'ส่ง ZIP ได้ครั้งละหนึ่งไฟล์ และห้ามปนกับไฟล์อื่น' : null
  const { name, code, headers } = LANGUAGES[language]
  const wrong = files.find((file) => ![...code, ...headers, ...EXTRAS].includes(extension(file.name)))
  if (wrong) return `${wrong.name} ไม่ใช่ไฟล์ของภาษา ${name}`
  return files.some((file) => code.includes(extension(file.name))) ? null : `ไม่พบไฟล์โค้ดภาษา ${name}`
}

function SubmitForm({ assignment, crumbs }: { assignment: Assignment; crumbs: { to: string; label: string }[] }) {
  const user = useUser()
  const toast = useToast()
  const navigate = useNavigate()
  const now = useNow()
  // เก็บโค้ดที่เขียนค้างไว้เฉพาะในแท็บนี้ และล้างเมื่อส่งหรือออกจากระบบ
  const draftKey = `oj:draft:${user.id}:${assignment.id}`
  const [language, setLanguage] = useState<Language>(assignment.allowed_languages[0])
  const [writing, setWriting] = useState(() => sessionStorage.getItem(draftKey) !== null)
  const [code, setCode] = useState(() => sessionStorage.getItem(draftKey) ?? '')
  const [files, setFiles] = useState<File[]>([])
  const [error, setError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const deadline = assignment.phase === 'late' ? assignment.late_until : assignment.due_at
  const chosen = LANGUAGES[language]
  const sending = writing ? (code.trim() ? [new File([code], chosen.main)] : []) : files

  function add(added: File[]) {
    // ไฟล์ชื่อเดิมแทนที่ไฟล์เก่า
    const names = new Set(added.map((file) => file.name))
    setFiles([...files.filter((file) => !names.has(file.name)), ...added])
    setError(null)
    const found = added.map((file) => languageOf(file.name)).find(Boolean)
    if (found && assignment.allowed_languages.includes(found)) setLanguage(found)
  }

  async function send() {
    const body = new FormData()
    body.set('language', language)
    for (const file of sending) body.append('files', file)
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
      <div className="reading">
        {error && <div className="alert alert-danger" role="alert">{error}</div>}
        <fieldset>
          <legend>ภาษา</legend>
          <div className="choices">
            {assignment.allowed_languages.map((item) => (
              <label key={item}>
                <input type="radio" name="language" value={item} checked={language === item} onChange={() => { setLanguage(item); setError(null) }} />
                {LANGUAGES[item].name}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="tabs" role="group" aria-label="วิธีส่ง">
          <button type="button" aria-pressed={!writing} onClick={() => { setWriting(false); setError(null) }}>อัปโหลดไฟล์</button>
          <button type="button" aria-pressed={writing} onClick={() => { setWriting(true); setError(null) }}>เขียนหรือวางโค้ด</button>
        </div>
        {writing ? (
          <>
            <div className="code-box">
              <div className="bar"><span>{chosen.main}</span></div>
              <Code
                label={`โค้ดภาษา ${chosen.name}`}
                language={language}
                value={code}
                onChange={(value) => {
                  setCode(value)
                  sessionStorage.setItem(draftKey, value)
                }}
              />
            </div>
            <p className="form-text">ใช้คีย์บอร์ด: กด Esc แล้วกด Tab เพื่อออกจากช่องโค้ด</p>
          </>
        ) : (
          <>
            <FileDrop
              label="ไฟล์โค้ด"
              multiple
              accept={[...chosen.code, ...chosen.headers, ...EXTRAS, '.zip'].join(',')}
              help={`ไฟล์ ${chosen.code.join(' ')} หลายไฟล์ หรือ ZIP หนึ่งไฟล์ รวมไม่เกิน 10 MB`}
              onFiles={add}
            />
            {files.length > 0 && (
              <ul className="file-list" aria-label="ไฟล์ที่จะส่ง">
                {files.map((file) => (
                  <li key={file.name}>
                    <span className="name">{file.name}</span>
                    <span className="size">{fileSize(file.size)}</span>
                    <button type="button" className="btn btn-quiet btn-sm" aria-label={`เอา ${file.name} ออก`} onClick={() => setFiles(files.filter((other) => other !== file))}>เอาออก</button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        <button
          type="button"
          className="btn btn-primary mt-4"
          onClick={() => {
            const problem = check(sending, language)
            setError(problem)
            setConfirming(!problem)
          }}
        >
          ตรวจรายการก่อนส่ง
        </button>
      </div>
      {confirming && (
        <FormDialog title={`ส่งครั้งที่ ${assignment.attempts + 1}?`} submitLabel="ส่งโค้ด" onSubmit={send} onClose={() => setConfirming(false)}>
          <dl className="facts">
            <dt>งาน</dt><dd>{assignment.title}</dd>
            <dt>ภาษา</dt><dd>{chosen.name}</dd>
          </dl>
          <ul className="file-list">
            {sending.map((file) => <li key={file.name}><span className="name">{file.name}</span><span className="size">{fileSize(file.size)}</span></li>)}
          </ul>
          {assignment.attempts > 0 && <p className="mt-3 mb-0">ระบบจะนับครั้งนี้แทนครั้งก่อน</p>}
        </FormDialog>
      )}
    </>
  )
}
