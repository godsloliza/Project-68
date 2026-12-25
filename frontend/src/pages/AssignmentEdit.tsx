import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { toast } from '../alerts'
import { api, apiAll, errorText, type Assignment, type Course, type Language, type Schedule, type TestCase, type Trial } from '../api'
import { StatusBadge } from '../components/Badge'
import { WeightBar } from '../components/Charts'
import { Area, Field, Select } from '../components/Field'
import { JudgingBar } from '../components/JudgingBar'
import { PageHeader } from '../components/PageHeader'
import { AI_POLICIES, type AiPolicy } from '../ai'
import { RubricEditor } from '../components/RubricEditor'
import { Schedules } from '../components/Schedules'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { TestCases } from '../components/TestCases'
import { limits, needsRuntime, RUNTIME_MEMORY_MB, RUNTIME_SECONDS } from '../judging'
import { TrialRun } from '../components/TrialRun'
import { LANGUAGES } from '../languages'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { courseTitle } from '../course'

const STEPS = [['details', 'รายละเอียด'], ['schedule', 'กำหนดเวลา'], ['cases', 'ชุดทดสอบ'], ['grading', 'เกณฑ์คะแนน'], ['review', 'ตรวจทาน']]
const loadCourses = (path: string) => apiAll<Course>(path)

/** สร้างและแก้ไขงานเป็นขั้นตอน ขั้นแรกบันทึกเป็นฉบับร่าง จึงกลับมาทำต่อภายหลังได้ */
export function AssignmentEdit() {
  const { id } = useParams()
  return id ? <Edit key={id} id={id} /> : <Create />
}

function Steps({ id, step }: { id?: string; step: string }) {
  return (
    <ol className="steps">
      {STEPS.map(([value, label]) => (
        <li key={value}>
          {id ? <Link to={`/assignments/${id}/edit?step=${value}`} aria-current={step === value ? 'step' : undefined}>{label}</Link>
            : <span aria-current={step === value ? 'step' : undefined}>{label}</span>}
        </li>
      ))}
    </ol>
  )
}

const CRUMBS = [{ to: '/assignments', label: 'งาน' }]

function Create() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { data, error, status, retry } = useApi('/courses', loadCourses)
  const courses = data?.filter((course) => course.can_edit && !course.is_closed)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  return (
    <>
      <PageHeader title="สร้างงาน" crumbs={CRUMBS} description="บันทึกเป็นฉบับร่างก่อน นักศึกษาจะยังไม่เห็นจนกว่าจะเผยแพร่" />
      {!courses ? <Loading /> : courses.length === 0 ? (
        <EmptyState art="people" title="ยังไม่มีวิชาที่คุณสร้างงานได้" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>
          สร้างงานได้เฉพาะในวิชาที่คุณเป็นผู้รับผิดชอบและยังเปิดอยู่
        </EmptyState>
      ) : (
        <>
          <Steps step="details" />
          <DetailsForm
            submitLabel="บันทึกฉบับร่างและไปต่อ"
            onSave={async (body, courseId) => {
              const made = await api<Assignment>(`/courses/${courseId}/assignments`, { method: 'POST', body })
              navigate(`/assignments/${made.id}/edit?step=schedule`, { replace: true })
            }}
          >
            <Select label="วิชา" name="course_id" defaultValue={params.get('course') ?? undefined} required>
              {courses.map((course) => <option key={course.id} value={course.id}>{courseTitle(course.code, course.name)}</option>)}
            </Select>
          </DetailsForm>
        </>
      )}
    </>
  )
}

function Edit({ id }: { id: string }) {
  const [params] = useSearchParams()
  const step = params.get('step') ?? 'details'
  const navigate = useNavigate()
  const path = `/assignments/${id}`
  const { data: assignment, error, status, retry, reload } = useApi<Assignment>(path)
  const cases = useApi<TestCase[]>(`${path}/test-cases`)
  const schedules = useApi<Schedule[]>(`${path}/schedules`)

  const failed = error ? { error, status, retry } : cases.error ? cases : schedules.error ? schedules : null
  if (failed?.error) return <ErrorState message={failed.error} status={failed.status} onRetry={failed.retry} />
  if (!assignment || !cases.data || !schedules.data) return <Loading lines={8} />
  if (!assignment.can_edit) return <ErrorState message="" status={403} onRetry={retry} />

  const next = STEPS[STEPS.findIndex(([value]) => value === step) + 1]
  const nextLink = next && <Link className="btn btn-primary" to={`${path}/edit?step=${next[0]}`}>ถัดไป: {next[1]}</Link>

  return (
    <>
      <PageHeader
        title={`แก้ไข ${assignment.title}`}
        badge={<StatusBadge status={assignment.status} />}
        description={courseTitle(assignment.course_code, assignment.course_name)}
        crumbs={[...CRUMBS, { to: path, label: assignment.title }]}
      />
      <Steps id={id} step={step} />
      {['cases', 'details', 'grading'].includes(step) && <JudgingBar assignmentId={assignment.id} editing version={assignment} />}
      {step === 'schedule' && (
        <section className="block" data-aos="fade-up">
          <Schedules assignmentId={assignment.id} schedules={schedules.data} onChanged={schedules.reload} />
          <div className="buttons mt-4">{nextLink}</div>
        </section>
      )}
      {step === 'cases' && (
        <>
          <TestCases assignmentId={assignment.id} cases={cases.data} canEdit onChanged={cases.reload} />
          <TrialRun assignment={assignment} cases={cases.data} />
          <div className="buttons mt-4">{nextLink}</div>
        </>
      )}
      {step === 'grading' && <RubricEditor assignment={assignment} next={nextLink} onSaved={reload} />}
      {step === 'review' && <Review assignment={assignment} cases={cases.data} schedules={schedules.data} />}
      {step === 'details' && (
        <DetailsForm
          key={assignment.id}
          assignment={assignment}
          submitLabel="บันทึกและไปต่อ"
          onSave={async (body) => {
            await api(path, { method: 'PUT', body })
            toast('บันทึกรายละเอียดแล้ว')
            reload()
            navigate(`${path}/edit?step=schedule`)
          }}
        />
      )}
    </>
  )
}

interface DetailsProps {
  assignment?: Assignment
  submitLabel: string
  onSave: (body: unknown, courseId: string) => Promise<void>
  children?: ReactNode
}

function DetailsForm({ assignment, submitLabel, onSave, children }: DetailsProps) {
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const [languages, setLanguages] = useState(assignment?.allowed_languages ?? (Object.keys(LANGUAGES) as Language[]))
  const [seconds, setSeconds] = useState(String((assignment?.time_limit_ms ?? 1000) / 1000))

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const number = (name: string) => Number(form.get(name))
    if (languages.length === 0) {
      setError('เลือกภาษาที่รับอย่างน้อยหนึ่งภาษา')
      return
    }
    setBusy(true)
    setError(undefined)
    try {
      await onSave(
        {
          title: form.get('title'),
          description: form.get('description'),
          allowed_languages: languages,
          max_score: number('max_score'),
          late_penalty_percent: number('late_penalty_percent'),
          max_attempts: form.get('max_attempts') ? number('max_attempts') : null,
          time_limit_ms: Math.round(number('time_limit') * 1000),
          memory_limit_mb: number('memory_limit_mb'),
          ai_policy: form.get('ai_policy') || null,
        },
        String(form.get('course_id')),
      )
    } catch (problem) {
      setError(errorText(problem))
      setBusy(false)
    }
  }

  return (
    <form className="edit-grid" onSubmit={submit}>
      <section className="panel" data-aos="fade-up">
        <h2>โจทย์</h2>
        {error && <div className="alert alert-danger" role="alert">{error}</div>}
        {children}
        <Field label="ชื่องาน" name="title" defaultValue={assignment?.title} maxLength={255} required />
        <Area label="โจทย์" help="อธิบายสิ่งที่ต้องทำ รูปแบบข้อมูลเข้า และรูปแบบผลลัพธ์" name="description" rows={16} maxLength={50000} defaultValue={assignment?.description} />
      </section>
      <section className="panel" data-aos="fade-up">
        <h2>เงื่อนไขการตรวจ</h2>
        <fieldset>
          <legend>ภาษาที่รับ</legend>
          <div className="choices">
            {(Object.keys(LANGUAGES) as Language[]).map((language) => (
              <label key={language}>
                <input type="checkbox" name="allowed_languages" value={language} checked={languages.includes(language)} onChange={(event) => setLanguages(event.target.checked ? [...languages, language] : languages.filter((item) => item !== language))} />
                {LANGUAGES[language].name}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="field-row">
          <Field label="เวลารันต่อชุด (วินาที)" name="time_limit" type="number" step={0.1} min={0.1} max={10} value={seconds} onChange={(event) => setSeconds(event.target.value)} required />
          <Field label="หน่วยความจำ (MB)" name="memory_limit_mb" type="number" min={16} max={1024} defaultValue={assignment?.memory_limit_mb ?? 256} required />
        </div>
        <div role="status">
          {needsRuntime(languages) && (
            <p className={Number(seconds) < RUNTIME_SECONDS ? 'form-text problem' : 'form-text'}>
              งานที่รับ Java หรือ C# แนะนำอย่างน้อย {RUNTIME_SECONDS} วินาที เพราะสองภาษานี้อ่านข้อมูลจำนวนมากได้ช้าในช่วงแรก และได้หน่วยความจำอย่างน้อย {RUNTIME_MEMORY_MB} MB เสมอ
            </p>
          )}
        </div>
        <div className="field-row">
          <Field label="คะแนนเต็ม" name="max_score" type="number" min={1} max={1000} defaultValue={assignment?.max_score ?? 100} required />
          <Field label="ส่งได้กี่ครั้ง" help="เว้นว่างคือไม่จำกัด" name="max_attempts" type="number" min={1} max={1000} defaultValue={assignment?.max_attempts ?? ''} />
        </div>
        <Field label="หักคะแนนเมื่อส่งช้า (%)" help="ใช้กับกลุ่มที่เปิดรับส่งช้า" name="late_penalty_percent" type="number" min={0} max={100} defaultValue={assignment?.late_penalty_percent ?? 0} required />
        <fieldset>
          <legend>การใช้ AI</legend>
          <div className="choices">
            <label><input type="radio" name="ai_policy" value="" defaultChecked={!assignment?.ai_policy} />ยังไม่กำหนด</label>
            {(Object.keys(AI_POLICIES) as AiPolicy[]).map((name) => <label key={name}><input type="radio" name="ai_policy" value={name} defaultChecked={assignment?.ai_policy === name} />{AI_POLICIES[name].name}</label>)}
          </div>
          <p className="form-text">นักศึกษาเห็นข้อนี้ในหน้างาน ไม่มีผลต่อคะแนน</p>
        </fieldset>
        <button type="submit" className="btn btn-primary w-100" disabled={busy}>{submitLabel}</button>
      </section>
    </form>
  )
}

function trialText(trial: Trial | null): string {
  if (!trial) return 'ยังไม่ได้ทดลองรันด้วยเฉลย แนะนำให้ลองก่อนเผยแพร่'
  if (trial.check.outdated) return 'ชุดทดสอบเปลี่ยนหลังจากทดลองรันครั้งล่าสุด ควรทดลองใหม่'
  if (trial.check.verdict === null) return 'การทดลองรันยังไม่เสร็จ'
  return trial.check.verdict === 'accepted' ? 'เฉลยผ่านทุกชุด' : 'เฉลยยังไม่ผ่านทุกชุด ควรตรวจชุดทดสอบอีกครั้ง'
}

function Review({ assignment, cases, schedules }: { assignment: Assignment; cases: TestCase[]; schedules: Schedule[] }) {
  const navigate = useNavigate()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const trial = useApi<Trial | null>(`/assignments/${assignment.id}/trial`).data
  const dated = schedules.filter((item) => item.opens_at)
  const hidden = cases.filter((item) => item.is_hidden).length
  const edit = (step: string) => <Link to={`/assignments/${assignment.id}/edit?step=${step}`}>แก้ไข</Link>

  async function publish() {
    setBusy(true)
    setError(undefined)
    try {
      await api(`/assignments/${assignment.id}/status`, { method: 'PATCH', body: { status: 'published' } })
      toast('เผยแพร่งานแล้ว')
      navigate(`/assignments/${assignment.id}`)
    } catch (problem) {
      setError(errorText(problem))
      setBusy(false)
    }
  }

  return (
    <div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <div className="review-grid">
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>รายละเอียด</h2>{edit('details')}</div>
        <dl className="facts">
          <dt>ภาษาที่รับ</dt><dd>{assignment.allowed_languages.map((item) => LANGUAGES[item].name).join(', ')}</dd>
          <dt>คะแนนเต็ม</dt><dd>{assignment.max_score}</dd>
          <dt>ส่งช้า</dt><dd>หัก {assignment.late_penalty_percent}% ในกลุ่มที่เปิดรับส่งช้า</dd>
          <dt>จำนวนครั้ง</dt><dd>{assignment.max_attempts ? `ส่งได้ ${assignment.max_attempts} ครั้ง` : 'ไม่จำกัด'} ใช้ครั้งล่าสุด</dd>
          <dt>ขีดจำกัดการรัน</dt><dd>{limits(assignment)} ต่อชุด</dd>
        </dl>
      </section>
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>กำหนดเวลา</h2>{edit('schedule')}</div>
        {dated.length === 0 ? <p className="problem mb-0">ยังไม่ได้กำหนดเวลาให้กลุ่มใด</p> : (
          <dl className="facts">
            {dated.map((item) => (
              <div key={item.section_id} className="d-contents">
                <dt>กลุ่ม {item.section_name}</dt>
                <dd>เปิด {dateTime(item.opens_at!)} {item.due_at ? `ส่งภายใน ${dateTime(item.due_at)}` : 'ไม่มีกำหนดส่ง'}</dd>
              </div>
            ))}
          </dl>
        )}
      </section>
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>ชุดทดสอบ</h2>{edit('cases')}</div>
        {cases.length === 0 ? <p className="problem mb-0">ยังไม่มีชุดทดสอบ</p> : <p className="mb-0">เปิดเผย {cases.length - hidden} ชุด ซ่อน {hidden} ชุด</p>}
        {cases.length > 0 && trial !== undefined && <p className="mt-2 mb-0">{trialText(trial)}</p>}
      </section>
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>เกณฑ์คะแนน</h2>{edit('grading')}</div>
        {assignment.rubric ? <WeightBar weights={assignment.rubric.weights} /> : <p className="mb-0">จากชุดทดสอบอย่างเดียว</p>}
      </section>
      </div>
      <div className="buttons mt-4">
        {assignment.status === 'draft' && <button type="button" className="btn btn-primary" disabled={busy || cases.length === 0 || dated.length === 0} onClick={publish}>เผยแพร่งาน</button>}
        <Link className={assignment.status === 'draft' ? 'btn btn-quiet' : 'btn btn-primary'} to={`/assignments/${assignment.id}`}>
          {assignment.status === 'draft' ? 'เก็บเป็นฉบับร่าง' : 'เสร็จสิ้น'}
        </Link>
      </div>
    </div>
  )
}
