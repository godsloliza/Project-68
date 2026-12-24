import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type Course, type Section } from '../api'
import { useUser } from '../auth'
import { CourseFields } from '../components/CourseFields'
import { Field } from '../components/Field'
import { FormDialog } from '../components/FormDialog'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { courseBody } from '../courseBody'
import { useToast } from '../toast'

export function Courses() {
  return useUser().role === 'student' ? <MyCourses /> : <ManageCourses />
}

function MyCourses() {
  const toast = useToast()
  const [version, setVersion] = useState(0)
  const [joining, setJoining] = useState(false)

  async function join(values: Record<string, string>) {
    const section = await api<Section>('/sections/join', { method: 'POST', body: values })
    toast(`เข้าร่วม ${section.course_code} กลุ่ม ${section.name} แล้ว`)
    setVersion((n) => n + 1)
  }

  return (
    <>
      <div className="page-head">
        <h1>รายวิชาของฉัน</h1>
        <button type="button" className="btn btn-primary" onClick={() => setJoining(true)}>เข้าร่วมวิชา</button>
      </div>
      <section className="panel">
        <PagedList<Section> path="/sections" version={version} icon="bi-journal" empty="คุณยังไม่ได้เข้าร่วมวิชาใด ขอรหัสเข้าร่วมจากอาจารย์ผู้สอน">
          {(sections) => (
            <ul className="courses">
              {sections.map((section) => (
                <li key={section.id}>
                  <span className="code">{section.course_code}</span>
                  <span className="title">
                    {section.course_name}
                    <small>กลุ่ม {section.name} ภาคเรียน {section.term} ผู้สอน {section.teacher.full_name}</small>
                  </span>
                  {(section.is_closed || section.course_closed) && <span className="off">ปิดแล้ว</span>}
                </li>
              ))}
            </ul>
          )}
        </PagedList>
      </section>
      {joining && (
        <FormDialog title="เข้าร่วมวิชา" submitLabel="เข้าร่วม" onSubmit={join} onClose={() => setJoining(false)}>
          <Field label="รหัสเข้าร่วม" help="รหัส 10 ตัวที่ได้จากอาจารย์ผู้สอน" name="join_code" maxLength={16} autoComplete="off" autoCapitalize="characters" required autoFocus />
        </FormDialog>
      )}
    </>
  )
}

function ManageCourses() {
  const user = useUser()
  const toast = useToast()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [creating, setCreating] = useState(false)
  const path = search ? `/courses?${new URLSearchParams({ search })}` : '/courses'

  async function create(values: Record<string, string>) {
    const course = await api<Course>('/courses', { method: 'POST', body: courseBody(values) })
    toast('สร้างวิชาแล้ว เพิ่มกลุ่มเรียนต่อได้เลย')
    navigate(`/courses/${course.id}`)
  }

  return (
    <>
      <div className="page-head">
        <h1>รายวิชา</h1>
        <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>สร้างวิชา</button>
      </div>
      <div className="filter">
        <SearchBox label="ค้นหารหัสหรือชื่อวิชา" onSearch={setSearch} />
      </div>
      <section className="panel">
        <PagedList<Course> key={path} path={path} icon="bi-journal" empty={search ? 'ไม่พบวิชาที่ค้นหา' : 'ยังไม่มีรายวิชา กดสร้างวิชาเพื่อเริ่มต้น'}>
          {(courses) => (
            <ul className="courses">
              {courses.map((course) => (
                <li key={course.id}>
                  <span className="code">{course.code}</span>
                  <span className="title">
                    <Link to={`/courses/${course.id}`}>{course.name}</Link>
                    <small>ผู้รับผิดชอบ {course.teacher.full_name}</small>
                  </span>
                  {course.is_closed && <span className="off">ปิดแล้ว</span>}
                </li>
              ))}
            </ul>
          )}
        </PagedList>
      </section>
      {creating && (
        <FormDialog title="สร้างวิชา" submitLabel="สร้างวิชา" onSubmit={create} onClose={() => setCreating(false)}>
          <CourseFields teacher={user} />
        </FormDialog>
      )}
    </>
  )
}
