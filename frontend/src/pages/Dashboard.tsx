import { Fragment, type ReactNode } from 'react'
import { Link } from 'react-router'
import { checked, rated, unchecked } from '../ai'
import type { Assignment, AuditLog, Dashboard as Data, Judge, Page, Section, Submission } from '../api'
import { actionName, describe } from '../auditText'
import { useUser } from '../auth'
import { Agenda } from '../components/Agenda'
import { AssignmentTable } from '../components/AssignmentTable'
import { JudgeOffline } from '../components/CheckView'
import { Bars, WorkScores, WorkShare } from '../components/Charts'
import { Checklist, Console, Tiles, type Check, type Tile } from '../components/Console'
import { Gauge } from '../components/Gauge'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { courseName, courseTitle } from '../course'
import { isPending } from '../judging'
import { LANGUAGES } from '../languages'
import { clock, dayMonth, timeLeft } from '../time'
import { useApi } from '../useApi'
import { useNow } from '../useNow'
import { usePoll } from '../usePoll'

const DAY = new Intl.DateTimeFormat('th-TH', { day: 'numeric', month: 'long', timeZone: 'UTC' })

/** ยอดเดียวกับหน้ารายงาน */
function WorkPanel({ work }: Pick<Data, 'work'>) {
  const mine = useUser().role === 'student'
  return (
    <section className="panel" data-aos="fade-up">
      <div className="section-head"><h2>{mine ? 'งานของฉัน' : 'ผลการส่งงาน'}</h2><Link to="/reports">ดูรายงาน</Link></div>
      <WorkShare work={work} unit={mine ? 'งาน' : 'รายการ'} linked />
      {!mine && <p className="form-text mb-0">1 รายการ คือนักศึกษา 1 คนใน 1 งาน</p>}
    </section>
  )
}

function Trends({ trend, scores, children }: Pick<Data, 'trend' | 'scores'> & { children?: ReactNode }) {
  const mine = useUser().role === 'student'
  const total = trend.reduce((sum, item) => sum + item.submissions, 0)
  return (
    <div className={children ? 'columns overview three' : 'columns overview'}>
      {children}
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>การส่ง 14 วันล่าสุด</h2><b>{total.toLocaleString('th-TH')} ครั้ง</b></div>
        {total === 0 ? <p className="mb-0">ยังไม่มีการส่งในช่วงนี้</p>
          : <Bars unit="ครั้ง" caption="จำนวนครั้งที่ส่งในแต่ละวัน" items={trend.map((item) => ({ label: String(Number(item.day.slice(8))), full: DAY.format(new Date(item.day)), value: item.submissions }))} />}
      </section>
      <section className="panel" data-aos="fade-up">
        <h2>{mine ? 'คะแนนของแต่ละงาน' : 'คะแนนเฉลี่ยของแต่ละงาน'}</h2>
        {scores.length === 0 ? <p className="mb-0">คะแนนจะขึ้นเมื่อมีงานที่ตรวจเสร็จแล้ว</p>
          : <WorkScores caption="เทียบกับคะแนนเต็ม จากการส่งครั้งล่าสุด" items={scores.map((item) => ({ id: item.id, title: item.title, percent: item.average_percent, note: mine ? '' : `${item.graded} คน` }))} />}
      </section>
    </div>
  )
}

/** ส่งแล้วกี่ส่วนของที่ต้องส่งทั้งหมด */
const Sent = ({ done, total, label }: { done: number; total: number; label: string }) => (
  <Gauge part={done / total}><p className="gauge-text"><b>{done.toLocaleString('th-TH')}</b> จาก {total.toLocaleString('th-TH')}<span>{label}</span></p></Gauge>
)

const average = (work: Data['work']) => (work.average_percent === null ? 'ยังไม่มี' : `${Math.round(work.average_percent)}%`)

/** ไม่มีภาษาที่วัดผ่านเกณฑ์ก็ไม่มีระดับ จึงนับสิ่งที่เปิดดูในโค้ดได้แทน ยังไม่ตรวจเลยต้องไม่ขึ้นเป็นศูนย์ */
function aiCheck(ai: Data['ai']): Check {
  if (ai && rated(ai)) return { label: 'โค้ดที่คล้าย AI เขียนมาก', value: ai.high, unit: 'รายการ', hint: 'ค่าประมาณ ไม่ใช่หลักฐาน', icon: 'bi-robot', to: '/ai-checks?level=high', alert: ai.high > 0 }
  const check = { label: 'พบข้อความจากการคุยกับ AI', unit: 'รายการ', icon: 'bi-robot', to: '/ai-checks', hint: '' }
  if (!ai?.submitted) return { ...check, value: 'ยังไม่มีการส่ง' }
  const [done, left] = [checked(ai), unchecked(ai)]
  if (ai.traces) {
    const rest = ai.waiting ? `กำลังตรวจอีก ${ai.waiting}` : `ยังไม่ได้ตรวจ ${left}`
    return { ...check, value: ai.traces, to: '/ai-checks?level=traces', alert: true, hint: done === ai.submitted ? `ตรวจครบ ${done} รายการแล้ว` : `ตรวจแล้ว ${done} จาก ${ai.submitted} ${rest}` }
  }
  if (ai.waiting) return { ...check, value: `กำลังตรวจ ${ai.waiting} รายการ` }
  if (left) return { ...check, label: 'ยังไม่ได้ตรวจการใช้ AI', value: left, alert: true, hint: done ? `ตรวจแล้ว ${done} จาก ${ai.submitted} ยังไม่พบข้อความจาก AI เปิดเพื่อสั่งตรวจที่เหลือ` : 'เปิดเพื่อสั่งตรวจทั้งหมดในครั้งเดียว' }
  return { ...check, value: 0 }
}

/** เรื่องที่อาจารย์และผู้ดูแลระบบเห็นเหมือนกัน เรียงตามความเร่งด่วน ทุกข้อเปิดรายการที่มีจำนวนเท่ากัน */
const checks = ({ stats, similarity, ai }: Data): Check[] => [
  { label: 'ระบบตรวจไม่สำเร็จ', value: stats.failed ?? 0, unit: 'รายการ', icon: 'bi-tools', to: '/submissions?state=error', hint: 'เปิดแล้วสั่งตรวจอีกครั้ง คะแนนจะยังไม่ขึ้นจนกว่าจะตรวจสำเร็จ', alert: !!stats.failed },
  { label: 'เกณฑ์เปลี่ยน ควรตรวจซ้ำ', value: stats.outdated ?? 0, unit: 'รายการ', icon: 'bi-arrow-repeat', to: '/submissions?state=outdated', hint: 'คะแนนนี้มาจากชุดทดสอบหรือเกณฑ์เดิม', alert: !!stats.outdated },
  { label: 'คู่ที่โค้ดคล้ายกัน', value: similarity?.runs ? similarity.notable : 'ยังไม่วิเคราะห์', unit: 'คู่', icon: 'bi-files', to: '/similarity', hint: 'ควรเปิดเทียบโค้ด ใช้ประกอบการพิจารณาเท่านั้น', alert: !!similarity?.runs && similarity.notable > 0 },
  aiCheck(ai),
  { label: 'รอตรวจ', value: stats.waiting ?? 0, unit: 'รายการ', icon: 'bi-hourglass', to: '/submissions?state=waiting', hint: '' },
]

const attention = (items: Check[]) => {
  const count = items.filter((item) => item.alert).length
  return count ? `มี ${count} เรื่องที่ควรดู` : 'วันนี้ไม่มีเรื่องค้าง'
}

const classTiles = (work: Data['work'], assignments: number): Tile[] => [
  { label: 'นักศึกษาที่ส่งงานแล้ว', value: work.submitters, unit: 'คน', icon: 'bi-send-check', to: '/students?sent=true' },
  { label: 'คะแนนเฉลี่ย', value: average(work), icon: 'bi-bullseye', to: '/students' },
  { label: 'งานทั้งหมด', value: assignments, unit: 'งาน', icon: 'bi-file-earmark-code', to: '/assignments' },
]

const VIEWS = { student: StudentHome, teacher: TeacherHome, admin: AdminHome }

export function Dashboard() {
  const user = useUser()
  const { data, error, status, retry } = useApi<Data>('/dashboard')
  const View = VIEWS[user.role]
  return (
    <>
      {error ? <><PageHeader title="ภาพรวม" /><ErrorState message={error} status={status} onRetry={retry} /></>
        : !data ? <><Console headline="กำลังรวบรวมข้อมูล" /><Loading lines={6} /></>
        : <View {...data} />}
    </>
  )
}

function StudentHome({ stats, sections, work, trend, scores }: Data) {
  const todo = useApi<Page<Assignment>>('/assignments?state=todo&limit=6')
  const sent = useApi<Page<Submission>>('/submissions?limit=3')
  usePoll(!!sent.data?.items.some(isPending), sent.reload)
  const now = useNow()
  const next = todo.data?.items.find((item) => item.phase === 'open' || item.phase === 'late')
  const deadline = next && (next.phase === 'late' ? next.late_until : next.due_at)
  return (
    <>
      <Console
        headline={next ? `งานถัดไป ${next.title}` : stats.courses === 0 ? 'เข้าร่วมวิชาแรกของคุณ' : todo.data ? 'ไม่มีงานที่ต้องส่งตอนนี้' : 'กำลังหางานถัดไป'}
        detail={next ? <>{courseTitle(next.course_code, next.course_name)} <b>{deadline ? timeLeft(deadline, now) : 'ไม่มีกำหนดส่ง'}</b></> : undefined}
        action={next && <Link className="btn btn-amber" to={`/assignments/${next.id}`}>เปิดงานนี้</Link>}
      >
        {stats.assignments > 0 && <Sent done={stats.submitted} total={stats.assignments} label="งานที่ส่งแล้ว" />}
      </Console>
      <Tiles items={[
        { label: 'งานที่ต้องส่ง', value: stats.todo, unit: 'งาน', icon: 'bi-inbox', to: '/assignments?state=todo' },
        { label: 'งานที่ส่งแล้ว', value: stats.submitted, unit: 'งาน', icon: 'bi-send-check', to: '/assignments?state=submitted' },
        { label: 'งานที่ขาดส่ง', value: stats.missed, unit: 'งาน', icon: 'bi-calendar-x', to: '/assignments?state=missed', alert: true },
        { label: 'คะแนนเฉลี่ย', value: stats.average_percent === undefined ? 'ยังไม่มี' : `${stats.average_percent}%`, icon: 'bi-bullseye', to: '/reports' },
      ]} />
      <div className="split">
        <div>
        <section className="block" data-aos="fade-up">
          <div className="section-head">
            <h2>ต้องส่งต่อไป</h2>
            <Link to="/assignments">ดูงานทั้งหมด {stats.assignments} งาน</Link>
          </div>
          {todo.error ? <ErrorState message={todo.error} onRetry={todo.retry} /> : !todo.data ? <Loading /> : todo.data.items.length > 0 ? (
            <Agenda items={todo.data.items} />
          ) : stats.courses === 0 ? (
            <EmptyState art="people" title="เริ่มจากเข้าร่วมวิชา" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>
              ขอรหัสเข้าร่วม 10 ตัวจากอาจารย์ แล้วงานของวิชาจะขึ้นที่นี่
            </EmptyState>
          ) : (
            <EmptyState art="done" title="ไม่มีงานค้างส่ง">เมื่ออาจารย์เปิดงานใหม่ งานจะขึ้นที่นี่เรียงตามกำหนดส่ง</EmptyState>
          )}
        </section>
        {sections.length > 0 && (
          <section className="block" data-aos="fade-up">
            <div className="section-head"><h2>วิชาของฉัน</h2><Link to="/courses">ดูทั้งหมด {stats.courses} วิชา</Link></div>
            <Sections items={sections} />
          </section>
        )}
        </div>
        <div>
          <section className="block" data-aos="fade-up">
            <div className="section-head">
              <h2>ส่งล่าสุด</h2>
              {!!sent.data?.total && <Link to="/submissions">ดูทั้งหมด</Link>}
            </div>
            {sent.error ? <ErrorState message={sent.error} onRetry={sent.retry} /> : !sent.data ? <Loading lines={3} /> : sent.data.items.length > 0
              ? <SubmissionLedger items={sent.data.items} />
              : <EmptyState title="ยังไม่เคยส่งโค้ด" />}
          </section>
        </div>
      </div>
      {stats.assignments > 0 && <Trends trend={trend} scores={scores}><WorkPanel work={work} /></Trends>}
    </>
  )
}

function TeacherHome(data: Data) {
  const { stats, sections, work, trend, scores } = data
  const open = useApi<Page<Assignment>>('/assignments?state=published&limit=6')
  const now = useNow()
  // งานที่ยังไม่เลยกำหนด แต่มีกลุ่มที่สอนยังไม่ได้รับงาน
  const unscheduled = open.data?.items.filter((item) => item.unscheduled_sections > 0 && (!item.due_at || new Date(item.due_at).getTime() > now)).slice(0, 3) ?? []
  const items: Check[] = [
    ...unscheduled.map((item) => ({ label: `ยังไม่กำหนดเวลา ${item.title}`, value: item.unscheduled_sections, unit: 'กลุ่ม', icon: 'bi-calendar-plus', to: `/assignments/${item.id}?tab=schedule`, hint: 'กลุ่มที่ยังไม่มีเวลาจะไม่เห็นงานนี้', alert: true })),
    ...checks(data),
    { label: 'งานฉบับร่าง', value: stats.drafts ?? 0, unit: 'งาน', icon: 'bi-pencil-square', to: '/assignments?state=draft', hint: '' },
  ]
  return (
    <>
      <Console
        headline={stats.courses === 0 ? 'เริ่มจากสร้างวิชาแรก' : attention(items)}
        detail={stats.courses > 0 ? `ดูแล ${stats.courses} วิชา นักศึกษา ${stats.students} คน` : 'เพิ่มวิชาและกลุ่มเรียน แล้วแจกรหัสเข้าร่วมให้นักศึกษา'}
        action={stats.courses > 0 ? <Link className="btn btn-amber" to="/assignments/new">สร้างงาน</Link> : <Link className="btn btn-amber" to="/courses">ไปหน้ารายวิชา</Link>}
      >
        {work.expected > 0 && <Sent done={work.submitted} total={work.expected} label="รายการที่ส่งแล้ว" />}
      </Console>
      {stats.courses > 0 && (
        <>
          <Tiles items={[
            { label: 'นักศึกษาในกลุ่มที่สอน', value: stats.students, unit: 'คน', icon: 'bi-people', to: '/students' },
            ...classTiles(work, stats.assignments),
          ]} />
          <div className="first-look">
            <Checklist items={items} />
            <WorkPanel work={work} />
          </div>
        </>
      )}
      {stats.waiting > 0 && <JudgeOffline />}
      {stats.assignments > 0 && <Trends trend={trend} scores={scores} />}
      <div className="split">
        <section className="block" data-aos="fade-up">
          <div className="section-head">
            <h2>งานที่เผยแพร่อยู่</h2>
            <Link to="/assignments">ดูงานทั้งหมด</Link>
          </div>
          {open.error ? <ErrorState message={open.error} onRetry={open.retry} /> : !open.data ? <Loading /> : open.data.items.length > 0 ? (
            <AssignmentTable items={open.data.items} />
          ) : stats.courses === 0 ? (
            <EmptyState art="people" title="เริ่มจากสร้างวิชา" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>
              สร้างวิชาและกลุ่มเรียน แจกรหัสเข้าร่วมให้นักศึกษา แล้วจึงสร้างงาน
            </EmptyState>
          ) : (
            <EmptyState title="ยังไม่มีงานที่เผยแพร่">งานที่เผยแพร่จะแสดงจำนวนคนที่ส่งแล้วที่นี่</EmptyState>
          )}
        </section>
        <div>
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">กลุ่มที่สอน</h2>
            {sections.length > 0 ? <Sections items={sections} /> : <EmptyState art="people" title="ยังไม่มีกลุ่มเรียนที่สอน" />}
          </section>
        </div>
      </div>
    </>
  )
}

function AdminHome(data: Data) {
  const { stats, sections, work, trend, scores } = data
  const logs = useApi<Page<AuditLog>>('/audit-logs?limit=6')
  const judge = useApi<Judge>('/judge').data
  const items = checks(data)
  return (
    <>
      <Console
        headline={attention(items)}
        detail={judge && (judge.online ? 'ตัวตรวจโค้ดทำงานปกติ' : 'ตัวตรวจโค้ดหยุดอยู่ งานที่ส่งมาจะรอจนกว่าจะเปิดอีกครั้ง')}
        action={<Link className="btn btn-amber" to="/users">จัดการผู้ใช้</Link>}
      >
        {work.expected > 0 && <Sent done={work.submitted} total={work.expected} label="รายการที่ส่งแล้ว" />}
      </Console>
      <Tiles items={[
        { label: 'บัญชีนักศึกษา', value: stats.student_accounts ?? 0, unit: 'บัญชี', icon: 'bi-mortarboard', to: '/users?role=student' },
        ...classTiles(work, stats.assignments ?? 0),
      ]} />
      <div className="first-look">
        <Checklist items={items} />
        <WorkPanel work={work} />
      </div>
      {stats.waiting > 0 && <JudgeOffline />}
      {stats.assignments > 0 && <Trends trend={trend} scores={scores} />}
      <div className="split">
        <section className="block" data-aos="fade-up">
          <div className="section-head">
            <h2>เหตุการณ์ล่าสุด</h2>
            <Link to="/audit-logs">ดูบันทึกทั้งหมด</Link>
          </div>
          {logs.error ? <ErrorState message={logs.error} onRetry={logs.retry} /> : !logs.data ? <Loading lines={6} /> : (
            <ul className="ledger">
              {logs.data.items.map((log) => (
                <li key={log.id}>
                  <div className="gutter"><b>{clock(log.created_at)}</b><small>{dayMonth(log.created_at)}</small></div>
                  <div className="line">{actionName(log.action)}<small><span>{log.actor?.email ?? 'ไม่ทราบผู้ใช้'}</span><span>{describe(log)}</span></small></div>
                </li>
              ))}
            </ul>
          )}
        </section>
        <div>
          <section className="panel" data-aos="fade-up">
            <h2>ในระบบ</h2>
            <dl className="facts counts">
              <dt><Link to="/users?role=teacher">อาจารย์</Link></dt><dd>{stats.teacher_accounts ?? 0} บัญชี</dd>
              <dt><Link to="/users?role=admin">ผู้ดูแลระบบ</Link></dt><dd>{stats.admin_accounts ?? 0} บัญชี</dd>
              <dt><Link to="/users?status=disabled">บัญชีที่ปิดใช้งาน</Link></dt><dd>{stats.disabled_accounts ?? 0} บัญชี</dd>
              <dt><Link to="/courses">รายวิชา</Link></dt><dd>{stats.courses ?? 0} วิชา</dd>
            </dl>
            {judge && (
              <details className="versions">
                <summary>ภาษาที่ตรวจได้ {judge.languages.filter((item) => item.version).length} จาก {judge.languages.length} ภาษา</summary>
                <dl className="facts counts">
                  {judge.languages.map((item) => <Fragment key={item.language}><dt>{LANGUAGES[item.language].name}</dt><dd>{item.version ?? 'ยังไม่พร้อม'}</dd></Fragment>)}
                </dl>
              </details>
            )}
          </section>
        <section className="block" data-aos="fade-up">
          <h2 className="mb-3">กลุ่มเรียนล่าสุด</h2>
          {sections.length > 0 ? <Sections items={sections} /> : (
            <EmptyState art="people" title="ยังไม่มีกลุ่มเรียน" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>สร้างวิชาแล้วเพิ่มกลุ่มเรียนให้อาจารย์</EmptyState>
          )}
        </section>
        </div>
      </div>
    </>
  )
}

function Sections({ items }: { items: Section[] }) {
  return (
    <ul className="ledger">
      {items.map((section) => (
        <OpenRow as="li" key={section.id} to={section.can_manage ? `/sections/${section.id}` : `/assignments?course=${section.course_id}`}>
          <div className="gutter"><b>{section.course_code}</b></div>
          <div className="line">
            <Link to={section.can_manage ? `/sections/${section.id}` : `/assignments?course=${section.course_id}`}>{courseName(section.course_code, section.course_name)}</Link>
            <small><span>กลุ่ม {section.name}</span><span>ภาคเรียน {section.term}</span>{section.student_count !== null && <span>นักศึกษา {section.student_count} คน</span>}</small>
          </div>
        </OpenRow>
      ))}
    </ul>
  )
}
