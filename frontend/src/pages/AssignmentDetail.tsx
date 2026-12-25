import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, type Assignment, type Page, type RosterRow, type Schedule, type Submission, type TestCase } from '../api'
import { useUser } from '../auth'
import { StudentName } from '../components/Avatar'
import { AI_POLICIES } from '../ai'
import { AI_TITLE, AiTab } from '../components/AiCheck'
import { Progress } from '../components/AssignmentTable'
import { Badge, LateBadge, PhaseBadge, ResultBadge, StatusBadge } from '../components/Badge'
import { RubricCard } from '../components/Breakdown'
import { JudgingBar } from '../components/JudgingBar'
import { FilterBar } from '../components/FilterBar'
import { OpenRow } from '../components/OpenRow'
import { Tabs } from '../components/Tabs'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { Schedules } from '../components/Schedules'
import { SearchBox } from '../components/SearchBox'
import { Similarity } from '../components/Similarity'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { CaseData, TestCases } from '../components/TestCases'
import { TrialRun } from '../components/TrialRun'
import { isPending, limits, points } from '../judging'
import { LANGUAGES } from '../languages'
import { dateTime, timeLeft } from '../time'
import { useApi } from '../useApi'
import { useNow } from '../useNow'
import { usePoll } from '../usePoll'
import { courseTitle } from '../course'

export function AssignmentDetail() {
  const { id } = useParams()
  const student = useUser().role === 'student'
  const { data, error, status, retry, reload } = useApi<Assignment>(`/assignments/${id}`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return student ? <StudentView assignment={data} /> : <StaffView assignment={data} reload={reload} />
}

const crumbs = (assignment: Assignment, course: string) => [
  { to: '/assignments', label: 'งาน' },
  { to: course, label: courseTitle(assignment.course_code, assignment.course_name) },
]

function Limits({ assignment }: { assignment: Assignment }) {
  return (
    <>
      <dt>ภาษาที่รับ</dt><dd>{assignment.allowed_languages.map((item) => LANGUAGES[item].name).join(', ')}</dd>
      <dt>คะแนนเต็ม</dt><dd>{assignment.max_score}</dd>
      <dt>ส่งได้</dt><dd>{assignment.max_attempts ? `${assignment.max_attempts} ครั้ง` : 'ไม่จำกัดครั้ง'} นับครั้งล่าสุด</dd>
      <dt>ขีดจำกัดการรัน</dt><dd>{limits(assignment)}</dd>
    </>
  )
}

const Problem = ({ text }: { text: string }) =>
  text.trim() ? <div className="prose">{text}</div> : <p className="mb-0">ยังไม่มีคำอธิบายโจทย์</p>

// ---------- นักศึกษา ----------

function StudentView({ assignment }: { assignment: Assignment }) {
  const now = useNow()
  const cases = useApi<TestCase[]>(`/assignments/${assignment.id}/test-cases`)
  const history = useApi<Page<Submission>>(`/submissions?assignment_id=${assignment.id}&limit=50`)
  usePoll(!!history.data?.items.some(isPending), history.reload)
  const latest = history.data?.items[0]
  const samples = cases.data?.filter((item) => !item.is_hidden) ?? []
  const hidden = (cases.data?.length ?? 0) - samples.length
  const full = assignment.max_attempts !== null && assignment.attempts >= assignment.max_attempts
  const accepting = assignment.phase === 'open' || assignment.phase === 'late'
  const deadline = assignment.phase === 'late' ? assignment.late_until : assignment.due_at

  return (
    <>
      <PageHeader
        title={assignment.title}
        badge={assignment.phase && <PhaseBadge phase={assignment.phase} />}
        crumbs={crumbs(assignment, `/assignments?course=${assignment.course_id}`)}
        description={accepting && deadline ? `${timeLeft(deadline, now)} ปิดรับ ${dateTime(deadline)}` : undefined}
        actions={accepting && !full && <Link className="btn btn-primary" to={`/assignments/${assignment.id}/submit`}>{assignment.attempts ? 'ส่งอีกครั้ง' : 'ส่งโค้ด'}</Link>}
      />
      <div className="split">
        <div>
          <section className="panel" data-aos="fade-up"><h2>โจทย์</h2><Problem text={assignment.description} /></section>
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">ตัวอย่างข้อมูล</h2>
            {cases.error ? <ErrorState message={cases.error} onRetry={cases.retry} /> : !cases.data ? <Loading lines={3} /> : (
              <>
                {samples.length === 0 && <EmptyState title="งานนี้ไม่มีตัวอย่างข้อมูล" />}
                {samples.map((item, index) => (
                  <article className="case" key={item.id}>
                    <div className="case-head"><h3>ตัวอย่างที่ {index + 1}</h3></div>
                    <CaseData input={item.input_data ?? ''} output={item.expected_output ?? ''} />
                  </article>
                ))}
                {hidden > 0 && <p className="mt-3 mb-0">มีข้อมูลทดสอบที่ซ่อนไว้อีก {hidden} ชุด</p>}
              </>
            )}
          </section>
        </div>
        <div>
          <section className="panel" data-aos="fade-up">
            <h2>เงื่อนไข</h2>
            <dl className="facts">
              <dt>กำหนดส่ง</dt><dd>{assignment.due_at ? dateTime(assignment.due_at) : 'ไม่มีกำหนด'}</dd>
              <dt>ส่งช้า</dt><dd>{assignment.late_until ? `ถึง ${dateTime(assignment.late_until)} หัก ${assignment.late_penalty_percent}%` : 'ไม่รับ'}</dd>
              <Limits assignment={assignment} />
              <dt>การใช้ AI</dt><dd>{assignment.ai_policy ? AI_POLICIES[assignment.ai_policy].student : 'อาจารย์ยังไม่ได้กำหนด ถามอาจารย์ก่อนใช้'}</dd>
            </dl>
            <p className="form-text mb-0">อาจารย์อาจใช้ระบบช่วยดูร่องรอยการใช้ AI ในโค้ด เพื่อประกอบการพูดคุย ผลนี้ไม่มีผลต่อคะแนน</p>
          </section>
          {assignment.rubric && <RubricCard rubric={assignment.rubric} />}
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">การส่งของฉัน</h2>
            {latest && latest.score !== null && <p className="score"><b>{points(latest.score)}</b> จาก {assignment.max_score}</p>}
            {full && <p>ส่งครบ {assignment.max_attempts} ครั้งแล้ว</p>}
            {history.error ? <ErrorState message={history.error} onRetry={history.retry} /> : !history.data ? <Loading lines={3} /> : history.data.items.length > 0
              ? <SubmissionLedger items={history.data.items} sameAssignment />
              : <EmptyState title="ยังไม่ได้ส่ง">{accepting ? 'ส่งใหม่ได้เรื่อย ๆ ก่อนปิดรับ ระบบนับครั้งล่าสุด' : undefined}</EmptyState>}
          </section>
        </div>
      </div>
    </>
  )
}

// ---------- ผู้สอน ----------

function StaffView({ assignment, reload }: { assignment: Assignment; reload: () => void }) {
  const [params] = useSearchParams()
  const [rechecked, setRechecked] = useState(0)
  const path = `/assignments/${assignment.id}`
  const draft = assignment.status === 'draft'
  const tab = params.get('tab') ?? (draft ? 'problem' : '')
  const cases = useApi<TestCase[]>(`${path}/test-cases`)
  const schedules = useApi<Schedule[]>(`${path}/schedules`)
  const published = assignment.status === 'published'
  const navigate = useNavigate()

  async function toggle() {
    await api(`${path}/status`, { method: 'PATCH', body: { status: published ? 'closed' : 'published' } })
    toast(published ? 'ปิดงานแล้ว' : 'เปิดงานอีกครั้งแล้ว')
    reload()
    schedules.reload()
  }

  const ask = () => confirm({
    title: published ? 'ปิดงานนี้?' : 'เปิดงานนี้อีกครั้ง?',
    text: published ? 'ทุกกลุ่มจะส่งเพิ่มไม่ได้ทันที แต่ยังเปิดดูโจทย์และโค้ดที่ส่งแล้วได้ และเปิดกลับได้ภายหลัง' : 'กลุ่มที่ยังไม่เลยกำหนดจะส่งได้อีกครั้ง',
    action: published ? 'ปิดงาน' : 'เปิดงาน',
    danger: published,
    run: toggle,
  })

  const askRemove = () => confirm({
    title: 'ลบงานนี้ถาวร?',
    text: 'โจทย์ ชุดทดสอบ กำหนดเวลา โค้ดตั้งต้น และไฟล์รายงานของงานนี้จะหายไปและกู้คืนไม่ได้ ถ้ามีคนส่งแล้วระบบจะไม่ลบ ให้ปิดงานแทน',
    action: 'ลบถาวร',
    danger: true,
    run: async () => {
      await api(path, { method: 'DELETE' })
      toast('ลบงานแล้ว')
      navigate('/assignments', { replace: true })
    },
  })

  return (
    <>
      <PageHeader
        title={assignment.title}
        badge={<StatusBadge status={assignment.status} />}
        crumbs={crumbs(assignment, `/courses/${assignment.course_id}`)}
        actions={
          assignment.can_edit && (
            <>
              {assignment.submitted_count === 0 && <button type="button" className="btn btn-quiet" onClick={askRemove}>ลบงาน</button>}
              {!draft && <button type="button" className="btn btn-quiet" onClick={ask}>{published ? 'ปิดงาน' : 'เปิดงานอีกครั้ง'}</button>}
              <Link className={draft ? 'btn btn-primary' : 'btn btn-quiet'} to={`${path}/edit`}>{draft ? 'ทำต่อและเผยแพร่' : 'แก้ไขงาน'}</Link>
            </>
          )
        }
      />
      <Tabs label="ส่วนของงาน" name="tab" active={tab} alone items={[
        { value: '', label: 'นักศึกษา', icon: 'bi-people', count: assignment.student_count },
        { value: 'problem', label: 'โจทย์และชุดทดสอบ', icon: 'bi-list-check' },
        { value: 'schedule', label: 'กำหนดเวลา', icon: 'bi-calendar-event' },
        { value: 'similarity', label: 'ความคล้ายของโค้ด', icon: 'bi-files' },
        { value: 'ai', label: AI_TITLE, icon: 'bi-robot' },
      ]} />
      {!draft && tab !== 'similarity' && tab !== 'ai' && <JudgingBar assignmentId={assignment.id} version={cases.data} onRecheck={() => setRechecked((n) => n + 1)} />}
      {tab === '' && <Roster assignment={assignment} schedules={schedules.data ?? []} version={rechecked} />}
      {tab === 'problem' && (
        <div className="split">
          <div>
            <section className="panel" data-aos="fade-up"><h2>โจทย์</h2><Problem text={assignment.description} /></section>
            {cases.error ? <ErrorState message={cases.error} onRetry={cases.retry} /> : !cases.data ? <Loading /> : (
              <TestCases assignmentId={assignment.id} cases={cases.data} canEdit={assignment.can_edit} onChanged={cases.reload} />
            )}
            {assignment.can_edit && cases.data && <TrialRun assignment={assignment} cases={cases.data} />}
          </div>
          <div>
            <section className="panel" data-aos="fade-up">
              <h2>เงื่อนไข</h2>
              <dl className="facts">
                <Limits assignment={assignment} />
                <dt>ส่งช้า</dt><dd>หัก {assignment.late_penalty_percent}%</dd>
                <dt>การใช้ AI</dt><dd>{assignment.ai_policy ? AI_POLICIES[assignment.ai_policy].name : 'ยังไม่ได้กำหนด'}</dd>
                {!assignment.rubric && <><dt>วิธีคิดคะแนน</dt><dd>จากชุดทดสอบอย่างเดียว</dd></>}
              </dl>
            </section>
            {assignment.rubric && <RubricCard rubric={assignment.rubric} />}
          </div>
        </div>
      )}
      {tab === 'similarity' && <Similarity assignmentId={assignment.id} />}
      {tab === 'ai' && <AiTab assignment={assignment} />}
      {tab === 'schedule' && (schedules.error ? <ErrorState message={schedules.error} onRetry={schedules.retry} /> : !schedules.data ? <Loading /> : (
        <Schedules assignmentId={assignment.id} schedules={schedules.data} onChanged={() => { schedules.reload(); reload() }} />
      ))}
    </>
  )
}

function Roster({ assignment, schedules, version }: { assignment: Assignment; schedules: Schedule[]; version: number }) {
  const [search, setSearch] = useState('')
  const [section, setSection] = useState('')
  const [submitted, setSubmitted] = useState('')
  const query = new URLSearchParams()
  if (search) query.set('search', search)
  if (section) query.set('section_id', section)
  if (submitted) query.set('submitted', submitted)
  const path = `/assignments/${assignment.id}/roster?${query}`

  return (
    <>
      <FilterBar
        applied={[
          search && { label: `ค้นหา “${search}”`, clear: () => setSearch('') },
          section && { label: `กลุ่ม ${schedules.find((item) => String(item.section_id) === section)?.section_name ?? ''}`, clear: () => setSection('') },
          submitted && { label: submitted === 'true' ? 'ส่งแล้ว' : 'ยังไม่ส่ง', clear: () => setSubmitted('') },
        ]}
        onClear={() => { setSearch(''); setSection(''); setSubmitted('') }}
      >
        <Progress done={assignment.submitted_count} total={assignment.student_count} />
        <SearchBox label="ค้นหานักศึกษา" onSearch={setSearch} value={search} />
        <select className="form-select" aria-label="กลุ่มเรียน" value={section} onChange={(event) => setSection(event.target.value)}>
          <option value="">ทุกกลุ่มที่ดูแล</option>
          {schedules.filter((item) => item.opens_at).map((item) => <option key={item.section_id} value={item.section_id}>กลุ่ม {item.section_name}</option>)}
        </select>
        <select className="form-select" aria-label="สถานะการส่ง" value={submitted} onChange={(event) => setSubmitted(event.target.value)}>
          <option value="">ทุกคน</option>
          <option value="true">ส่งแล้ว</option>
          <option value="false">ยังไม่ส่ง</option>
        </select>
      </FilterBar>
      <PagedList<RosterRow>
        key={path}
        path={path}
        unit="คน"
        version={version}
        pending={isPending}
        empty={[...query].length > 0
          ? <EmptyState art="search" title="ไม่มีนักศึกษาที่ตรงกับตัวกรองนี้" />
          : <EmptyState art="people" title="ยังไม่มีนักศึกษาที่ได้รับงานนี้">กำหนดเวลาให้กลุ่มเรียน และตรวจว่ากลุ่มมีนักศึกษาแล้ว</EmptyState>}
      >
        {(rows) => (
          <div className="sheet">
            <table className="rows">
              <thead>
                <tr>
                  <th scope="col">นักศึกษา</th>
                  <th scope="col">กลุ่ม</th>
                  <th scope="col">สถานะ</th>
                  <th scope="col">ผลตรวจ</th>
                  <th scope="col">คะแนน</th>
                  <th scope="col">ส่งล่าสุด</th>
                  <th scope="col"><span className="visually-hidden">เปิดดู</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map(({ student, ...row }) => (
                  <OpenRow key={student.id} to={row.submission_id ? `/submissions/${row.submission_id}` : `/students/${student.id}`}>
                    <td data-label="นักศึกษา"><StudentName student={student}>{student.student_code ?? student.email}</StudentName></td>
                    <td data-label="กลุ่ม">{row.section_name}</td>
                    <td data-label="สถานะ">
                      <div className="buttons">
                        {row.submission_id ? <Badge tone="good" icon="bi-check-circle">{`ส่งแล้ว ${row.attempts} ครั้ง`}</Badge> : <Badge icon="bi-circle">ยังไม่ส่ง</Badge>}
                        {row.is_late && <LateBadge />}
                      </div>
                    </td>
                    <td data-label="ผลตรวจ" data-none={row.status ? undefined : ''}>{row.status ? <ResultBadge status={row.status} /> : '-'}</td>
                    <td data-label="คะแนน" data-none={row.score === null ? '' : undefined}>{row.score === null ? '-' : points(row.score)}</td>
                    <td data-label="ส่งล่าสุด" data-none={row.submitted_at ? undefined : ''}>{row.submitted_at ? dateTime(row.submitted_at) : '-'}</td>
                    <td className="actions">
                      <div>{row.submission_id && <Link className="btn btn-quiet btn-sm" to={`/submissions/${row.submission_id}`}>ดูโค้ด<span className="visually-hidden">ของ {student.full_name}</span></Link>}</div>
                    </td>
                  </OpenRow>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </PagedList>
    </>
  )
}
