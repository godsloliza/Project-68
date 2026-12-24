import { Link } from 'react-router'
import type { Assignment, AuditLog, Dashboard as Data, Page, Section, Submission } from '../api'
import { actionName, describe } from '../auditText'
import { useUser } from '../auth'
import { Agenda } from '../components/Agenda'
import { AssignmentTable } from '../components/AssignmentTable'
import { JudgeOffline } from '../components/CheckView'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { isPending } from '../judging'
import { clock, dayMonth } from '../time'
import { useApi } from '../useApi'
import { useNow } from '../useNow'
import { usePoll } from '../usePoll'

const VIEWS = { student: StudentHome, teacher: TeacherHome, admin: AdminHome }

export function Dashboard() {
  const user = useUser()
  const { data, error, status, retry } = useApi<Data>('/dashboard')
  const View = VIEWS[user.role]
  return (
    <>
      <PageHeader title="ภาพรวม" />
      {error ? <ErrorState message={error} status={status} onRetry={retry} /> : !data ? <Loading lines={6} /> : <View {...data} />}
    </>
  )
}

function StudentHome({ stats, sections }: Data) {
  const todo = useApi<Page<Assignment>>('/assignments?state=todo&limit=6')
  const sent = useApi<Page<Submission>>('/submissions?limit=4')
  usePoll(!!sent.data?.items.some(isPending), sent.reload)
  return (
    <>
      {stats.submitted > 0 && (
        <Stats items={[
          ['ส่งแล้ว', `${stats.submitted} จาก ${stats.assignments} งาน`],
          ['คะแนนเฉลี่ยของงานที่ตรวจแล้ว', stats.average_percent === undefined ? 'ยังไม่มี' : `${stats.average_percent}%`],
        ]} />
      )}
      <div className="split">
        <section className="block">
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
          <section className="block">
            <div className="section-head">
              <h2>ส่งล่าสุด</h2>
              {!!sent.data?.total && <Link to="/submissions">ดูทั้งหมด</Link>}
            </div>
            {sent.error ? <ErrorState message={sent.error} onRetry={sent.retry} /> : !sent.data ? <Loading lines={3} /> : sent.data.items.length > 0
              ? <SubmissionLedger items={sent.data.items} />
              : <EmptyState title="ยังไม่เคยส่งโค้ด" />}
          </section>
          {sections.length > 0 && (
            <section className="block">
              <h2 className="mb-3">วิชาของฉัน</h2>
              <Sections items={sections} />
            </section>
          )}
        </div>
      </div>
    </>
  )
}

function TeacherHome({ stats, sections }: Data) {
  const open = useApi<Page<Assignment>>('/assignments?state=published&limit=6')
  const drafts = useApi<Page<Assignment>>('/assignments?state=draft&limit=5')
  const now = useNow()
  // งานที่ยังไม่เลยกำหนด แต่มีกลุ่มที่สอนยังไม่ได้รับงาน
  const waiting = open.data?.items.filter((item) => item.unscheduled_sections > 0 && (!item.due_at || new Date(item.due_at).getTime() > now)).slice(0, 3) ?? []
  return (
    <>
      {stats.courses > 0 && (
        <Stats items={[
          ['นักศึกษา', stats.students], ['งาน', stats.assignments], ['รอตรวจ', stats.waiting],
          ['ผลไม่ล่าสุด', stats.outdated], ['ระบบขัดข้อง', stats.failed],
        ]} />
      )}
      {stats.waiting > 0 && <JudgeOffline />}
      <div className="split">
        <section className="block">
          <div className="section-head">
            <h2>งานที่เผยแพร่อยู่</h2>
            <Link className="btn btn-primary btn-sm" to="/assignments/new">สร้างงาน</Link>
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
            <section className="block">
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
          <section className="block">
            <h2 className="mb-3">กลุ่มที่สอน</h2>
            {sections.length > 0 ? <Sections items={sections} /> : <EmptyState title="ยังไม่มีกลุ่มเรียนที่สอน" />}
          </section>
        </div>
      </div>
    </>
  )
}

const ACCOUNTS = [
  ['student_accounts', 'นักศึกษา'],
  ['teacher_accounts', 'อาจารย์'],
  ['admin_accounts', 'ผู้ดูแลระบบ'],
  ['disabled_accounts', 'บัญชีที่ปิดใช้งาน'],
  ['courses', 'รายวิชา'],
  ['assignments', 'งาน'],
  ['waiting', 'โค้ดรอตรวจ'],
  ['failed', 'ตรวจไม่สำเร็จ'],
] as const

function AdminHome({ stats, sections }: Data) {
  const logs = useApi<Page<AuditLog>>('/audit-logs?limit=7')
  return (
    <>
      <Stats items={ACCOUNTS.map(([key, label]) => [label, stats[key] ?? 0])} />
      {stats.waiting > 0 && <JudgeOffline />}
      <div className="split">
        <section className="block">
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
        <section className="block">
          <h2 className="mb-3">กลุ่มเรียนล่าสุด</h2>
          {sections.length > 0 ? <Sections items={sections} /> : (
            <EmptyState title="ยังไม่มีกลุ่มเรียน" action={<Link className="btn btn-primary" to="/courses">ไปหน้ารายวิชา</Link>}>สร้างวิชาแล้วเพิ่มกลุ่มเรียนให้อาจารย์</EmptyState>
          )}
        </section>
      </div>
    </>
  )
}

function Stats({ items }: { items: [string, number | string][] }) {
  return (
    <dl className="stats">
      {items.map(([label, value]) => (
        <div key={label}><dt>{label}</dt><dd>{typeof value === 'number' ? value.toLocaleString('th-TH') : value}</dd></div>
      ))}
    </dl>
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
