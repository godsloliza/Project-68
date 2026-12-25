import { Link } from 'react-router'
import { checked, rated, unchecked } from '../ai'
import type { Assignment, AuditLog, Dashboard as Data, Judge, Page, Section, Submission } from '../api'
import { actionName, describe } from '../auditText'
import { useUser } from '../auth'
import { Agenda } from '../components/Agenda'
import { AssignmentTable } from '../components/AssignmentTable'
import { JudgeOffline } from '../components/CheckView'
import { Bars, WorkScores, WorkShare } from '../components/Charts'
import { Console, StatusRow, Tiles, Turnout, type Tile } from '../components/Console'
import { Gauge } from '../components/Gauge'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { courseName, courseTitle } from '../course'
import { isPending } from '../judging'
import { LANGUAGES } from '../languages'
import { clock, dayMonth, timeLeft } from '../time'
import { useApi } from '../useApi'
import { SimilarityPanel } from './Reports'
import { useNow } from '../useNow'
import { usePoll } from '../usePoll'

const DAY = new Intl.DateTimeFormat('th-TH', { day: 'numeric', month: 'long', timeZone: 'UTC' })

/** ยอดเดียวกับหน้ารายงาน */
function Overview({ work, trend, scores, unit }: Pick<Data, 'work' | 'trend' | 'scores'> & { unit: string }) {
  const mine = useUser().role === 'student'
  return (
    <div className={scores.length ? 'columns overview three' : 'columns overview'}>
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>{mine ? 'งานของฉัน' : 'การส่งงานของนักศึกษา'}</h2><Link to="/reports">ดูรายงาน</Link></div>
        <WorkShare work={work} unit={unit} />
        {!mine && <p className="form-text mb-0">1 รายการ คือนักศึกษา 1 คนใน 1 งานที่เปิดแล้ว นับเฉพาะการส่งครั้งล่าสุด</p>}
      </section>
      <section className="panel" data-aos="fade-up">
        <h2>การส่ง 14 วันล่าสุด</h2>
        <Bars unit="ครั้ง" caption="จำนวนครั้งที่ส่งในแต่ละวันตามเวลาไทย นับทุกครั้ง" items={trend.map((item) => ({ label: String(Number(item.day.slice(8))), full: DAY.format(new Date(item.day)), value: item.submissions }))} />
      </section>
      {scores.length > 0 && (
        <section className="panel" data-aos="fade-up">
          <h2>{mine ? 'คะแนนของแต่ละงาน' : 'คะแนนเฉลี่ยของแต่ละงาน'}</h2>
          <WorkScores caption="ร้อยละของคะแนนเต็ม จากการส่งครั้งล่าสุดของแต่ละคน" items={scores.map((item) => ({ id: item.id, title: item.title, percent: item.average_percent, note: mine ? '' : `${item.graded} คน` }))} />
        </section>
      )}
    </div>
  )
}

const average = (work: Data['work']) => (work.average_percent === null ? 'ยังไม่มี' : `${Math.round(work.average_percent)}%`)

/** ไม่มีภาษาที่วัดผ่านเกณฑ์ก็ไม่มีระดับ จึงนับสิ่งที่เปิดดูในโค้ดได้แทน ยังไม่ตรวจเลยต้องไม่ขึ้นเป็นศูนย์ */
function aiTile(ai: Data['ai']): Tile {
  if (ai && rated(ai)) return { label: 'โค้ดที่คล้าย AI เขียนมาก', value: ai.high, unit: 'รายการ', note: 'ค่าประมาณ ไม่ใช่หลักฐาน', icon: 'bi-robot', to: '/ai-checks?level=high' }
  const tile = { label: 'พบข้อความจากการคุยกับ AI', unit: 'รายการ', icon: 'bi-robot' }
  if (!ai?.submitted) return { ...tile, value: 'ยังไม่มีการส่ง', to: '/ai-checks' }
  const [done, left] = [checked(ai), unchecked(ai)]
  if (!done) return { ...tile, value: ai.waiting ? 'กำลังตรวจ' : 'ยังไม่ได้ตรวจ', note: ai.waiting ? `รอผล ${ai.waiting} รายการ` : `มี ${left} รายการ กดเพื่อสั่งตรวจ`, to: '/ai-checks' }
  return {
    ...tile, value: ai.traces, to: '/ai-checks?level=traces',
    note: done === ai.submitted ? `ตรวจครบ ${done} รายการแล้ว` : `ตรวจแล้ว ${done} จาก ${ai.submitted} ${ai.waiting ? `กำลังตรวจ ${ai.waiting}` : `ยังไม่ได้ตรวจ ${left}`}`,
  }
}

/** การ์ดที่อาจารย์และผู้ดูแลระบบเห็นเหมือนกัน ทุกใบเปิดรายการที่มีจำนวนเท่ากัน */
const classTiles = (work: Data['work'], similarity: Data['similarity'], ai: Data['ai'], assignments: number): Tile[] => [
  { label: 'นักศึกษาที่ส่งงานแล้ว', value: work.submitters, unit: 'คน', note: 'ส่งอย่างน้อย 1 งาน', icon: 'bi-send-check', to: '/students?sent=true' },
  { label: 'คะแนนเฉลี่ย', value: average(work), note: 'จากการส่งครั้งล่าสุด', icon: 'bi-bullseye', to: '/students' },
  { label: 'ผ่านทุกชุดทดสอบ', value: work.passed, unit: 'รายการ', note: `จากที่ส่งแล้ว ${work.submitted.toLocaleString('th-TH')} รายการ`, icon: 'bi-check-circle', to: '/submissions?state=passed' },
  { label: 'ยังไม่ผ่านทุกชุด', value: work.failed, unit: 'รายการ', note: `จากที่ส่งแล้ว ${work.submitted.toLocaleString('th-TH')} รายการ`, icon: 'bi-x-circle', to: '/submissions?state=failed' },
  { label: 'คู่ที่โค้ดคล้ายกัน', value: similarity?.runs ? similarity.notable : 'ยังไม่วิเคราะห์', unit: 'คู่', note: similarity?.runs ? 'ควรเปิดดู จากผลวิเคราะห์ล่าสุด' : undefined, icon: 'bi-files', to: '/similarity' },
  aiTile(ai),
  { label: 'งานทั้งหมด', value: assignments, unit: 'งาน', icon: 'bi-file-earmark-code', to: '/assignments' },
]
/** สถานะของคิวตรวจแยกจากการ์ดผลการเรียน การ์ดจึงมี 8 ใบเสมอและไม่เหลือใบเดียวในแถว */
const judging = (stats: Data['stats']): Tile[] => [
  { label: 'รอตรวจ', value: stats.waiting ?? 0, unit: 'รายการ', icon: 'bi-hourglass', to: '/submissions?state=waiting' },
  { label: 'ระบบตรวจไม่สำเร็จ', value: stats.failed ?? 0, unit: 'รายการ', icon: 'bi-tools', to: '/submissions?state=error', alert: true },
  ...(stats.outdated ? [{ label: 'เกณฑ์เปลี่ยน ควรตรวจซ้ำ', value: stats.outdated, unit: 'รายการ', icon: 'bi-arrow-repeat', to: '/submissions?state=outdated', alert: true }] : []),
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
  const sent = useApi<Page<Submission>>('/submissions?limit=4')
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
        {stats.assignments > 0 && <Gauge part={stats.submitted / stats.assignments}><p className="gauge-text"><b>{stats.submitted}</b> จาก {stats.assignments}<span>งานที่ส่งแล้ว</span></p></Gauge>}
      </Console>
      <Tiles items={[
        { label: 'งานที่ต้องส่ง', value: stats.todo, unit: 'งาน', icon: 'bi-inbox', to: '/assignments?state=todo' },
        { label: 'งานที่ส่งแล้ว', value: stats.submitted, unit: 'งาน', icon: 'bi-send-check', to: '/assignments?state=submitted' },
        ...(stats.missed ? [{ label: 'งานที่ขาดส่ง', value: stats.missed, unit: 'งาน', icon: 'bi-calendar-x', to: '/assignments?state=missed' }] : []),
        { label: 'คะแนนเฉลี่ย', value: stats.average_percent === undefined ? 'ยังไม่มี' : `${stats.average_percent}%`, icon: 'bi-bullseye', to: '/reports' },
        { label: 'วิชาที่เรียน', value: stats.courses, unit: 'วิชา', icon: 'bi-journals', to: '/courses' },
      ]} />
      {stats.assignments > 0 && <Overview work={work} trend={trend} scores={scores} unit="งาน" />}
      <div className="split">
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
          {sections.length > 0 && (
            <section className="block" data-aos="fade-up">
              <h2 className="mb-3">วิชาของฉัน</h2>
              <Sections items={sections} />
            </section>
          )}
        </div>
      </div>
    </>
  )
}

function TeacherHome({ stats, sections, work, trend, scores, similarity, ai }: Data) {
  const open = useApi<Page<Assignment>>('/assignments?state=published&limit=6')
  const drafts = useApi<Page<Assignment>>('/assignments?state=draft&limit=5')
  const now = useNow()
  // งานที่ยังไม่เลยกำหนด แต่มีกลุ่มที่สอนยังไม่ได้รับงาน
  const waiting = open.data?.items.filter((item) => item.unscheduled_sections > 0 && (!item.due_at || new Date(item.due_at).getTime() > now)).slice(0, 3) ?? []
  const shown = open.data?.items.filter((item) => item.student_count > 0) ?? []
  const done = shown.reduce((sum, item) => sum + item.submitted_count, 0)
  const total = shown.reduce((sum, item) => sum + item.student_count, 0)
  return (
    <>
      <Console
        headline={stats.courses === 0 ? 'เริ่มจากสร้างวิชาแรก' : total > 0 ? `นักศึกษาส่งงานแล้ว ${done} จาก ${total} รายการ` : 'ยังไม่มีงานที่เปิดให้ส่ง'}
        detail={total > 0 ? `รวมงานที่เผยแพร่ล่าสุด ${shown.length} งาน นักศึกษา 1 คนใน 1 งานนับเป็น 1 รายการ` : undefined}
        action={stats.courses > 0 && <Link className="btn btn-amber" to="/assignments/new">สร้างงาน</Link>}
      >
        {shown.length > 0 && <Turnout items={shown.toReversed().map((item) => ({ id: item.id, title: item.title, done: item.submitted_count, total: item.student_count }))} />}
      </Console>
      {stats.courses > 0 && (
        <>
          <Tiles items={[
            { label: 'นักศึกษาในกลุ่มที่สอน', value: stats.students, unit: 'คน', icon: 'bi-people', to: '/students' },
            ...classTiles(work, similarity, ai, stats.assignments),
          ]} />
          <StatusRow title="การตรวจโค้ด" items={judging(stats)} />
        </>
      )}
      {stats.waiting > 0 && <JudgeOffline />}
      {stats.assignments > 0 && <Overview work={work} trend={trend} scores={scores} unit="รายการ" />}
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
          {(waiting.length > 0 || !!drafts.data?.items.length) && (
            <section className="block" data-aos="fade-up">
              <h2 className="mb-3">ต้องจัดการ</h2>
              <ul className="ledger">
                {waiting.map((item) => (
                  <li key={item.id}>
                    <div className="gutter soon"><small>ยังไม่มีเวลา</small></div>
                    <div className="line"><Link to={`/assignments/${item.id}?tab=schedule`}>{item.title}</Link><small>กำหนดเวลาให้อีก {item.unscheduled_sections} กลุ่ม</small></div>
                  </li>
                ))}
                {drafts.data?.items.map((item) => (
                  <li key={item.id}>
                    <div className="gutter"><small>ฉบับร่าง</small></div>
                    <div className="line"><Link to={`/assignments/${item.id}/edit`}>{item.title}</Link><small>{item.course_code}</small></div>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {similarity && similarity.runs > 0 && <SimilarityPanel totals={similarity} to="/similarity" />}
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">กลุ่มที่สอน</h2>
            {sections.length > 0 ? <Sections items={sections} /> : <EmptyState art="people" title="ยังไม่มีกลุ่มเรียนที่สอน" />}
          </section>
        </div>
      </div>
    </>
  )
}

function AdminHome({ stats, sections, work, trend, scores, similarity, ai }: Data) {
  const logs = useApi<Page<AuditLog>>('/audit-logs?limit=7')
  const judge = useApi<Judge>('/judge').data
  return (
    <>
      <Console
        headline={stats.failed > 0 ? `ระบบตรวจไม่สำเร็จ ${stats.failed} รายการ` : stats.waiting > 0 ? `รอตรวจ ${stats.waiting} รายการ` : 'ตรวจครบทุกงานแล้ว'}
        detail={judge && (judge.online ? 'ตัวตรวจทำงานอยู่' : 'ตัวตรวจหยุดอยู่ งานที่ส่งมาจะรอจนกว่าจะเปิดอีกครั้ง')}
        action={<Link className="btn btn-amber" to="/users">จัดการผู้ใช้</Link>}
      >
        {judge && (
          <dl className="readout">
            {judge.languages.map((item) => <div key={item.language}><dt>{LANGUAGES[item.language].name}</dt><dd>{item.version ?? 'ยังไม่พร้อม'}</dd></div>)}
          </dl>
        )}
      </Console>
      <Tiles items={[
        { label: 'บัญชีนักศึกษา', value: stats.student_accounts ?? 0, unit: 'บัญชี', icon: 'bi-mortarboard', to: '/users?role=student' },
        ...classTiles(work, similarity, ai, stats.assignments ?? 0),
      ]} />
      <StatusRow title="การตรวจโค้ด" items={judging(stats)} />
      {stats.waiting > 0 && <JudgeOffline />}
      {stats.assignments > 0 && <Overview work={work} trend={trend} scores={scores} unit="รายการ" />}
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
              <dt><Link to="/assignments">งาน</Link></dt><dd>{stats.assignments ?? 0} งาน</dd>
            </dl>
          </section>
          {similarity && similarity.runs > 0 && <SimilarityPanel totals={similarity} to="/similarity" />}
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
        <li key={section.id}>
          <div className="gutter"><b>{section.course_code}</b></div>
          <div className="line">
            <Link to={section.can_manage ? `/sections/${section.id}` : `/assignments?course=${section.course_id}`}>{courseName(section.course_code, section.course_name)}</Link>
            <small><span>กลุ่ม {section.name}</span><span>ภาคเรียน {section.term}</span>{section.student_count !== null && <span>นักศึกษา {section.student_count} คน</span>}</small>
          </div>
        </li>
      ))}
    </ul>
  )
}
