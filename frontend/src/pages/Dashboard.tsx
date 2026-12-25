import { Link } from 'react-router'
import type { Assignment, AuditLog, Dashboard as Data, Judge, Page, Section, Submission } from '../api'
import { actionName, describe } from '../auditText'
import { useUser } from '../auth'
import { Agenda } from '../components/Agenda'
import { AssignmentTable } from '../components/AssignmentTable'
import { JudgeOffline } from '../components/CheckView'
import { Bars, WorkShare } from '../components/Charts'
import { Console, Tiles, Turnout } from '../components/Console'
import { Gauge } from '../components/Gauge'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { isPending } from '../judging'
import { LANGUAGES } from '../languages'
import { clock, dayMonth, timeLeft } from '../time'
import { useApi } from '../useApi'
import { SimilarityPanel } from './Reports'
import { useNow } from '../useNow'
import { usePoll } from '../usePoll'

const DAY = new Intl.DateTimeFormat('th-TH', { day: 'numeric', month: 'long', timeZone: 'UTC' })

/** ยอดเดียวกับหน้ารายงาน */
function Overview({ work, trend, unit }: Pick<Data, 'work' | 'trend'> & { unit: string }) {
  return (
    <div className="columns overview">
      <section className="panel" data-aos="fade-up">
        <div className="section-head"><h2>งานทั้งหมดที่เปิดแล้ว</h2><Link to="/reports">ดูรายงาน</Link></div>
        <WorkShare work={work} unit={unit} />
      </section>
      <section className="panel" data-aos="fade-up">
        <h2>การส่ง 14 วันล่าสุด</h2>
        <Bars unit="ครั้ง" caption="จำนวนครั้งที่ส่งในแต่ละวันตามเวลาไทย นับทุกครั้ง" items={trend.map((item) => ({ label: String(Number(item.day.slice(8))), full: DAY.format(new Date(item.day)), value: item.submissions }))} />
      </section>
    </div>
  )
}

const average = (work: Data['work']) => (work.average_percent === null ? 'ยังไม่มี' : `${Math.round(work.average_percent)}%`)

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

function StudentHome({ stats, sections, work, trend }: Data) {
  const todo = useApi<Page<Assignment>>('/assignments?state=todo&limit=6')
  const sent = useApi<Page<Submission>>('/submissions?limit=4')
  usePoll(!!sent.data?.items.some(isPending), sent.reload)
  const now = useNow()
  const next = todo.data?.items.find((item) => item.phase === 'open' || item.phase === 'late')
  const deadline = next && (next.phase === 'late' ? next.late_until : next.due_at)
  const left = stats.assignments - stats.submitted
  return (
    <>
      <Console
        headline={next ? `งานถัดไป ${next.title}` : stats.courses === 0 ? 'เข้าร่วมวิชาแรกของคุณ' : todo.data ? 'ไม่มีงานที่ต้องส่งตอนนี้' : 'กำลังหางานถัดไป'}
        detail={next ? <>{next.course_code} {next.course_name} <b>{deadline ? timeLeft(deadline, now) : 'ไม่มีกำหนดส่ง'}</b></> : undefined}
        action={next && <Link className="btn btn-amber" to={`/assignments/${next.id}`}>เปิดงานนี้</Link>}
      >
        {stats.assignments > 0 && <Gauge part={stats.submitted / stats.assignments}><p className="gauge-text"><b>{stats.submitted}</b> จาก {stats.assignments}<span>งานที่ส่งแล้ว</span></p></Gauge>}
      </Console>
      <Tiles items={[
        { label: 'ยังไม่ได้ส่ง', value: left, icon: 'bi-inbox', to: '/assignments?state=todo' },
        { label: 'ส่งแล้ว', value: stats.submitted, icon: 'bi-send-check', to: '/assignments?state=submitted' },
        { label: 'คะแนนเฉลี่ยของงานที่ตรวจแล้ว', value: stats.average_percent === undefined ? 'ยังไม่มี' : `${stats.average_percent}%`, icon: 'bi-bullseye' },
        { label: 'วิชาที่เรียน', value: stats.courses, icon: 'bi-journals', to: '/courses' },
      ]} />
      {stats.assignments > 0 && <Overview work={work} trend={trend} unit="งาน" />}
      <div className="split">
        <section className="block" data-aos="fade-up">
          <div className="section-head">
            <h2>ต้องส่งต่อไป</h2>
            <Link to="/assignments">ดูงานทั้งหมด {stats.assignments} งาน</Link>
          </div>
          {todo.error ? <ErrorState message={todo.error} onRetry={todo.retry} /> : !todo.data ? <Loading /> : todo.data.items.length > 0 ? (
            <Agenda items={todo.data.items} />
          ) : stats.courses === 0 ? (
            <EmptyState title="เริ่มจากเข้าร่วมวิชา" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>
              ขอรหัสเข้าร่วม 10 ตัวจากอาจารย์ผู้สอน แล้วงานของวิชาจะขึ้นที่นี่
            </EmptyState>
          ) : (
            <EmptyState title="ไม่มีงานค้างส่ง">เมื่ออาจารย์เปิดงานใหม่ งานจะขึ้นที่นี่เรียงตามกำหนดส่ง</EmptyState>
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

function TeacherHome({ stats, sections, work, trend, similarity }: Data) {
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
        headline={stats.courses === 0 ? 'เริ่มจากสร้างวิชาแรก' : total > 0 ? `ได้รับงานแล้ว ${done} จาก ${total} ชิ้น` : 'ยังไม่มีงานที่รอรับ'}
        detail={total > 0 ? `นับจากงานที่เผยแพร่ล่าสุด ${shown.length} งาน` : undefined}
        action={stats.courses > 0 && <Link className="btn btn-amber" to="/assignments/new">สร้างงาน</Link>}
      >
        {shown.length > 0 && <Turnout items={shown.toReversed().map((item) => ({ id: item.id, title: item.title, done: item.submitted_count, total: item.student_count }))} />}
      </Console>
      {stats.courses > 0 && (
        <Tiles items={[
          { label: 'นักศึกษา', value: stats.students, icon: 'bi-people', to: '/courses' },
          { label: 'ผู้ส่งงานแล้ว', value: work.submitters, icon: 'bi-send-check', to: '/submissions' },
          { label: 'คะแนนเฉลี่ย', value: average(work), icon: 'bi-bullseye', to: '/reports' },
          { label: 'ผ่านทุกชุด', value: work.passed, icon: 'bi-check-circle', to: '/reports' },
          { label: 'ยังไม่ผ่าน', value: work.failed, icon: 'bi-x-circle', to: '/reports' },
          { label: 'โค้ดคล้ายที่ควรดู', value: similarity?.runs ? similarity.notable : 'ยังไม่วิเคราะห์', icon: 'bi-files' },
          { label: 'งาน', value: stats.assignments, icon: 'bi-file-earmark-code', to: '/assignments' },
          { label: 'รอตรวจ', value: stats.waiting, icon: 'bi-hourglass', to: '/submissions' },
          ...(stats.outdated ? [{ label: 'ผลไม่ล่าสุด', value: stats.outdated, icon: 'bi-arrow-repeat', alert: true }] : []),
          ...(stats.failed ? [{ label: 'ระบบขัดข้อง', value: stats.failed, icon: 'bi-tools', alert: true }] : []),
        ]} />
      )}
      {stats.waiting > 0 && <JudgeOffline />}
      {stats.assignments > 0 && <Overview work={work} trend={trend} unit="รายการ" />}
      <div className="split">
        <section className="block" data-aos="fade-up">
          <div className="section-head">
            <h2>งานที่เผยแพร่อยู่</h2>
            <Link to="/assignments">ดูงานทั้งหมด</Link>
          </div>
          {open.error ? <ErrorState message={open.error} onRetry={open.retry} /> : !open.data ? <Loading /> : open.data.items.length > 0 ? (
            <AssignmentTable items={open.data.items} />
          ) : stats.courses === 0 ? (
            <EmptyState title="เริ่มจากสร้างวิชา" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>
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
          {similarity && similarity.runs > 0 && <SimilarityPanel totals={similarity} />}
          <section className="block" data-aos="fade-up">
            <h2 className="mb-3">กลุ่มที่สอน</h2>
            {sections.length > 0 ? <Sections items={sections} /> : <EmptyState title="ยังไม่มีกลุ่มเรียนที่สอน" />}
          </section>
        </div>
      </div>
    </>
  )
}

function AdminHome({ stats, sections, work, trend, similarity }: Data) {
  const logs = useApi<Page<AuditLog>>('/audit-logs?limit=7')
  const judge = useApi<Judge>('/judge').data
  return (
    <>
      <Console
        headline={stats.failed > 0 ? `ตรวจไม่สำเร็จ ${stats.failed} งาน` : stats.waiting > 0 ? `รอตรวจ ${stats.waiting} งาน` : 'ไม่มีโค้ดค้างตรวจ'}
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
        { label: 'นักศึกษา', value: stats.student_accounts ?? 0, icon: 'bi-mortarboard', to: '/users' },
        { label: 'ผู้ส่งงานแล้ว', value: work.submitters, icon: 'bi-send-check', to: '/submissions' },
        { label: 'คะแนนเฉลี่ย', value: average(work), icon: 'bi-bullseye', to: '/reports' },
        { label: 'ผ่านทุกชุด', value: work.passed, icon: 'bi-check-circle', to: '/reports' },
        { label: 'ยังไม่ผ่าน', value: work.failed, icon: 'bi-x-circle', to: '/reports' },
        { label: 'โค้ดคล้ายที่ควรดู', value: similarity?.runs ? similarity.notable : 'ยังไม่วิเคราะห์', icon: 'bi-files' },
        { label: 'อาจารย์', value: stats.teacher_accounts ?? 0, icon: 'bi-person-workspace', to: '/users' },
        { label: 'ผู้ดูแลระบบ', value: stats.admin_accounts ?? 0, icon: 'bi-shield-check', to: '/users' },
        { label: 'บัญชีที่ปิดใช้งาน', value: stats.disabled_accounts ?? 0, icon: 'bi-slash-circle', to: '/users' },
        { label: 'รายวิชา', value: stats.courses ?? 0, icon: 'bi-journals', to: '/courses' },
        { label: 'งาน', value: stats.assignments ?? 0, icon: 'bi-file-earmark-code', to: '/assignments' },
        { label: 'โค้ดรอตรวจ', value: stats.waiting ?? 0, icon: 'bi-hourglass', to: '/submissions' },
        { label: 'ตรวจไม่สำเร็จ', value: stats.failed ?? 0, icon: 'bi-tools', alert: true },
      ]} />
      {stats.waiting > 0 && <JudgeOffline />}
      {stats.assignments > 0 && <Overview work={work} trend={trend} unit="รายการ" />}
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
          {similarity && similarity.runs > 0 && <SimilarityPanel totals={similarity} />}
        <section className="block" data-aos="fade-up">
          <h2 className="mb-3">กลุ่มเรียนล่าสุด</h2>
          {sections.length > 0 ? <Sections items={sections} /> : (
            <EmptyState title="ยังไม่มีกลุ่มเรียน" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>สร้างวิชาแล้วเพิ่มกลุ่มเรียนให้อาจารย์</EmptyState>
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
            <Link to={section.can_manage ? `/sections/${section.id}` : `/assignments?course=${section.course_id}`}>{section.course_name}</Link>
            <small><span>กลุ่ม {section.name}</span><span>ภาคเรียน {section.term}</span>{section.student_count !== null && <span>นักศึกษา {section.student_count} คน</span>}</small>
          </div>
        </li>
      ))}
    </ul>
  )
}
