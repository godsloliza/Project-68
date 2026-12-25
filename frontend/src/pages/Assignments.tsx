import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import { apiAll, type Assignment, type Course } from '../api'
import { useUser } from '../auth'
import { Agenda } from '../components/Agenda'
import { AssignmentTable } from '../components/AssignmentTable'
import { TabLine } from '../components/Motion'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { EmptyState } from '../components/States'
import { courseTitle } from '../course'
import { useApi } from '../useApi'

const STUDENT_TABS = [['', 'ทั้งหมด'], ['todo', 'ต้องส่ง'], ['submitted', 'ส่งแล้ว'], ['missed', 'ขาดส่ง']]
const STAFF_TABS = [['', 'ทั้งหมด'], ['published', 'เผยแพร่แล้ว'], ['draft', 'ฉบับร่าง'], ['closed', 'ปิดแล้ว']]

const loadCourses = (path: string) => apiAll<Course>(path)

export function Assignments() {
  const student = useUser().role === 'student'
  const [params, setParams] = useSearchParams()
  const { data: courses } = useApi('/courses', loadCourses)
  const get = (name: string) => params.get(name) ?? ''
  const change = useCallback(
    (name: string, value: string) =>
      setParams((old) => {
        const next = new URLSearchParams(old)
        if (value) next.set(name, value)
        else next.delete(name)
        return next
      }, { replace: true }),
    [setParams],
  )
  const search = useCallback((text: string) => change('q', text), [change])

  const query = new URLSearchParams()
  for (const [from, to] of [['state', 'state'], ['course', 'course_id'], ['q', 'search'], ['sort', 'sort']]) {
    if (get(from)) query.set(to, get(from))
  }
  const path = `/assignments?${query}`
  const filtered = [...query].length > 0
  const course = get('course')

  return (
    <>
      <PageHeader title="งาน" actions={!student && <Link className="btn btn-primary" to={course ? `/assignments/new?course=${course}` : '/assignments/new'}>สร้างงาน</Link>} />
      <nav className="tabs" aria-label="สถานะงาน">
        {(student ? STUDENT_TABS : STAFF_TABS).map(([value, label]) => {
          const to = new URLSearchParams(params)
          if (value) to.set('state', value)
          else to.delete('state')
          return <Link key={value} to={`?${to}`} replace aria-current={get('state') === value ? 'page' : undefined}>{label}{get('state') === value && <TabLine group="state" active={value} />}</Link>
        })}
      </nav>
      <div className="filter">
        <SearchBox label="ค้นหาชื่องาน" onSearch={search} initial={get('q')} />
        <select className="form-select" aria-label="รายวิชา" value={course} onChange={(event) => change('course', event.target.value)}>
          <option value="">ทุกวิชา</option>
          {courses?.map((item) => <option key={item.id} value={item.id}>{courseTitle(item.code, item.name)}</option>)}
        </select>
        <select className="form-select" aria-label="เรียงตาม" value={get('sort')} onChange={(event) => change('sort', event.target.value)}>
          <option value="">{student ? 'ใกล้กำหนดส่งก่อน' : 'ใหม่ที่สุดก่อน'}</option>
          <option value="title">ชื่องาน</option>
        </select>
      </div>
      <PagedList<Assignment>
        key={path}
        path={path}
        empty={
          filtered ? <EmptyState art="search" title="ไม่มีงานที่ตรงกับตัวกรองนี้" action={<Link className="btn btn-quiet" to="/assignments">ล้างตัวกรอง</Link>} />
            : student ? <EmptyState title="ยังไม่มีงาน">งานจะขึ้นที่นี่เมื่ออาจารย์เผยแพร่และถึงเวลาเปิด</EmptyState>
            : <EmptyState title="ยังไม่มีงาน" action={<Link className="btn btn-primary" to="/assignments/new">สร้างงาน</Link>}>งานเริ่มเป็นฉบับร่าง นักศึกษาจะเห็นเมื่อเผยแพร่และถึงเวลาเปิดของกลุ่ม</EmptyState>
        }
      >
        {(items) => (student ? <Agenda items={items} /> : <AssignmentTable items={items} />)}
      </PagedList>
    </>
  )
}
