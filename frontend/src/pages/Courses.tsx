import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { toast } from '../alerts'
import { api, type Course, type Section } from '../api'
import { useUser } from '../auth'
import { Avatar } from '../components/Avatar'
import { ClosedBadge } from '../components/Badge'
import { CourseFields } from '../components/CourseFields'
import { Field } from '../components/Field'
import { FilterBar } from '../components/FilterBar'
import { FormDialog } from '../components/FormDialog'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { EmptyState, Invite } from '../components/States'
import { courseBody } from '../courseBody'
import { courseName } from '../course'

export function Courses() {
  return useUser().role === 'student' ? <MyCourses /> : <ManageCourses />
}

function MyCourses() {
  const [version, setVersion] = useState(0)
  const [joining, setJoining] = useState(false)

  async function join(values: Record<string, string>) {
    const section = await api<Section>('/sections/join', { method: 'POST', body: values })
    toast(`เข้าร่วม ${section.course_code} กลุ่ม ${section.name} แล้ว`)
    setVersion((n) => n + 1)
  }

  return (
    <>
      <PageHeader title="รายวิชาของฉัน" actions={<button type="button" className="btn btn-primary" onClick={() => setJoining(true)}>เข้าร่วมวิชา</button>} />
        <PagedList<Section>
          path="/sections"
          version={version}
          unit="วิชา"
          few={<Invite icon="bi-key" text="มีรหัสเข้าร่วม 10 ตัวจากอาจารย์อีกวิชาไหม ใส่รหัสแล้วงานของวิชานั้นจะขึ้นทันที"><button type="button" className="btn btn-quiet" onClick={() => setJoining(true)}>ใส่รหัสเข้าร่วม</button></Invite>}
          empty={<EmptyState art="people" title="คุณยังไม่ได้เข้าร่วมวิชาใด">ขอรหัสเข้าร่วม 10 ตัวจากอาจารย์ แล้วกดเข้าร่วมวิชา</EmptyState>}
        >
          {(sections) => (
            <ul className="ledger">
              {sections.map((section) => (
                <OpenRow as="li" key={section.id} to={`/assignments?course=${section.course_id}`}>
                  <div className="gutter"><b>{section.course_code}</b></div>
                  <div className="line">
                    <Link to={`/assignments?course=${section.course_id}`}>{courseName(section.course_code, section.course_name)}</Link>
                    <small><span>กลุ่ม {section.name}</span><span>ภาคเรียน {section.term}</span><span className="who inline"><Avatar person={section.teacher} /><span>ผู้สอน {section.teacher.full_name}</span></span></small>
                  </div>
                  <div className="end">{(section.is_closed || section.course_closed) && <ClosedBadge />}</div>
                </OpenRow>
              ))}
            </ul>
          )}
        </PagedList>
      {joining && (
        <FormDialog title="เข้าร่วมวิชา" submitLabel="เข้าร่วม" onSubmit={join} onClose={() => setJoining(false)}>
          <Field label="รหัสเข้าร่วม" help="รหัส 10 ตัวที่ได้จากอาจารย์" name="join_code" maxLength={16} autoComplete="off" autoCapitalize="characters" required />
        </FormDialog>
      )}
    </>
  )
}

function ManageCourses() {
  const user = useUser()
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
      <PageHeader title="รายวิชา" actions={<button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>สร้างวิชา</button>} />
      <FilterBar applied={[search && { label: `ค้นหา “${search}”`, clear: () => setSearch('') }]}>
        <SearchBox label="ค้นหารหัสหรือชื่อวิชา" onSearch={setSearch} value={search} />
      </FilterBar>
        <PagedList<Course>
          key={path}
          path={path}
          unit="วิชา"
          few={!search && <Invite icon="bi-journal-plus" text="สอนวิชาอื่นด้วยไหม เพิ่มวิชาแล้วแจกรหัสเข้าร่วมให้นักศึกษาได้เลย"><button type="button" className="btn btn-quiet" onClick={() => setCreating(true)}>เพิ่มวิชา</button></Invite>}
          empty={search
            ? <EmptyState art="search" title="ไม่พบวิชาที่ค้นหา">ลองค้นด้วยรหัสวิชา</EmptyState>
            : <EmptyState art="people" title="ยังไม่มีรายวิชา">สร้างวิชา แล้วเพิ่มกลุ่มเรียนเพื่อรับรหัสเข้าร่วมให้นักศึกษา</EmptyState>}
        >
          {(courses) => (
            <ul className="ledger">
              {courses.map((course) => (
                <OpenRow as="li" key={course.id} to={`/courses/${course.id}`}>
                  <div className="gutter"><b>{course.code}</b></div>
                  <div className="line">
                    <Link to={`/courses/${course.id}`}>{courseName(course.code, course.name)}</Link>
                    <small>ผู้รับผิดชอบ {course.teacher.full_name}</small>
                  </div>
                  <div className="end">{course.is_closed && <ClosedBadge />}</div>
                </OpenRow>
              ))}
            </ul>
          )}
        </PagedList>
      {creating && (
        <FormDialog title="สร้างวิชา" submitLabel="สร้างวิชา" onSubmit={create} onClose={() => setCreating(false)}>
          <CourseFields teacher={user} />
        </FormDialog>
      )}
    </>
  )
}
