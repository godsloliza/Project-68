import { Link } from 'react-router'
import type { Dashboard as Data } from '../api'
import { useUser } from '../auth'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { useApi } from '../useApi'

const STATS = {
  student: [
    ['courses', 'วิชาที่เรียน'],
    ['assignments', 'งานทั้งหมด'],
    ['open_assignments', 'งานที่ยังเปิดรับ'],
  ],
  teacher: [
    ['courses', 'วิชาที่สอน'],
    ['students', 'นักศึกษา'],
    ['assignments', 'งานทั้งหมด'],
  ],
  admin: [
    ['student_accounts', 'นักศึกษา'],
    ['teacher_accounts', 'อาจารย์'],
    ['admin_accounts', 'ผู้ดูแลระบบ'],
    ['disabled_accounts', 'บัญชีที่ปิดใช้งาน'],
    ['courses', 'รายวิชา'],
    ['assignments', 'งานทั้งหมด'],
  ],
} as const

const NO_COURSES = {
  student: 'คุณยังไม่ได้เข้าร่วมวิชาใด',
  teacher: 'คุณยังไม่มีกลุ่มเรียนที่สอน',
  admin: 'ยังไม่มีกลุ่มเรียนในระบบ',
}

export function Dashboard() {
  const user = useUser()
  const { data, error, retry } = useApi<Data>('/dashboard')

  return (
    <>
      <h1>ภาพรวม</h1>
      {error ? (
        <ErrorState message={error} onRetry={retry} />
      ) : !data ? (
        <Loading />
      ) : (
        <>
          <dl className={`stats ${user.role}`}>
            {STATS[user.role].map(([key, label]) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{(data.stats[key] ?? 0).toLocaleString('th-TH')}</dd>
              </div>
            ))}
          </dl>
          <section className="panel">
            <h2>กลุ่มเรียนล่าสุด</h2>
            {data.sections.length === 0 ? (
              <EmptyState icon="bi-journal">{NO_COURSES[user.role]}</EmptyState>
            ) : (
              <ul className="courses">
                {data.sections.map((section) => (
                  <li key={section.id}>
                    <span className="code">{section.course_code}</span>
                    <span className="title">
                      {section.can_manage ? <Link to={`/sections/${section.id}`}>{section.course_name}</Link> : section.course_name}
                      <small>กลุ่ม {section.name} ภาคเรียน {section.term}</small>
                    </span>
                    {section.join_code && (
                      <span className="join">
                        รหัสเข้าร่วม <code>{section.join_code}</code>
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </>
  )
}
