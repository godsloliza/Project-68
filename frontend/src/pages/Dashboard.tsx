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
  teacher: 'คุณยังไม่มีวิชาที่สอน',
  admin: 'ยังไม่มีรายวิชาในระบบ',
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
          <dl className="stats">
            {STATS[user.role].map(([key, label]) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{(data.stats[key] ?? 0).toLocaleString('th-TH')}</dd>
              </div>
            ))}
          </dl>
          <section className="panel">
            <h2>รายวิชาล่าสุด</h2>
            {data.courses.length === 0 ? (
              <EmptyState icon="bi-journal">{NO_COURSES[user.role]}</EmptyState>
            ) : (
              <ul className="courses">
                {data.courses.map((course) => (
                  <li key={course.id}>
                    <span className="code">{course.code}</span>
                    <span className="title">{course.name}</span>
                    {course.join_code && (
                      <span className="join">
                        รหัสเข้าร่วม <code>{course.join_code}</code>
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
