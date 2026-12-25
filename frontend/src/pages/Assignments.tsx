import { useCallback } from 'react'
import { Link } from 'react-router'
import { apiAll, type Assignment, type Course } from '../api'
import { useUser } from '../auth'
import { Agenda } from '../components/Agenda'
import { AssignmentTable } from '../components/AssignmentTable'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { EmptyState, Invite } from '../components/States'
import { Tabs } from '../components/Tabs'
import { courseTitle } from '../course'
import { useApi } from '../useApi'
import { useFilters } from '../useFilters'

const ALL = { value: '', label: 'ทั้งหมด', icon: 'bi-collection' }
const STUDENT_TABS = [ALL, { value: 'todo', label: 'ต้องส่ง', icon: 'bi-inbox' }, { value: 'submitted', label: 'ส่งแล้ว', icon: 'bi-send-check' }, { value: 'missed', label: 'ขาดส่ง', icon: 'bi-calendar-x' }]
const STAFF_TABS = [ALL, { value: 'published', label: 'เผยแพร่แล้ว', icon: 'bi-broadcast' }, { value: 'draft', label: 'ฉบับร่าง', icon: 'bi-pencil-square' }, { value: 'closed', label: 'ปิดแล้ว', icon: 'bi-lock' }]

const loadCourses = (path: string) => apiAll<Course>(path)

export function Assignments() {
  const student = useUser().role === 'student'
  const { get, set } = useFilters()
  const { data: courses } = useApi('/courses', loadCourses)
  const search = useCallback((q: string) => set({ q }), [set])

  const [course, word] = [get('course'), get('q')]
  const narrowed = new URLSearchParams()
  if (course) narrowed.set('course_id', course)
  if (word) narrowed.set('search', word)
  const { data: counts } = useApi<Record<string, number>>(`/assignments/counts?${narrowed}`) // ยอดบนแท็บนับตามวิชาและคำค้นที่เลือกอยู่
  const query = new URLSearchParams(narrowed)
  if (get('state')) query.set('state', get('state'))
  const filtered = query.size > 0
  if (get('sort')) query.set('sort', get('sort'))
  const path = `/assignments?${query}`
  const chosen = courses?.find((item) => String(item.id) === course)

  return (
    <>
      <PageHeader title="งาน" actions={!student && <Link className="btn btn-primary" to={course ? `/assignments/new?course=${course}` : '/assignments/new'}>สร้างงาน</Link>} />
      <Tabs label="สถานะงาน" name="state" active={get('state')} items={(student ? STUDENT_TABS : STAFF_TABS).map((tab) => ({ ...tab, count: counts?.[tab.value || 'all'] }))} />
      <FilterBar
        applied={[
          word && { label: `ค้นหา “${word}”`, clear: () => search('') },
          course && { label: chosen ? courseTitle(chosen.code, chosen.name) : 'วิชาที่เลือก', clear: () => set({ course: '' }) },
        ]}
        onClear={() => set({ q: '', course: '' })}
      >
        <SearchBox label="ค้นหาชื่องาน" onSearch={search} value={word} />
        <select className="form-select" aria-label="รายวิชา" value={course} onChange={(event) => set({ course: event.target.value })}>
          <option value="">ทุกวิชา</option>
          {courses?.map((item) => <option key={item.id} value={item.id}>{courseTitle(item.code, item.name)}</option>)}
        </select>
        <select className="form-select plain" aria-label="เรียงตาม" value={get('sort')} onChange={(event) => set({ sort: event.target.value })}>
          <option value="">{student ? 'ใกล้กำหนดส่งก่อน' : 'ใหม่ที่สุดก่อน'}</option>
          <option value="title">ชื่องาน</option>
        </select>
      </FilterBar>
      <PagedList<Assignment>
        key={path}
        path={path}
        unit="งาน"
        few={!filtered && (student
          ? <Invite icon="bi-bell" text="ครบทุกงานแล้ว เมื่ออาจารย์เปิดงานใหม่จะขึ้นที่นี่และมีการแจ้งเตือน" />
          : <Invite icon="bi-file-earmark-plus" text="เตรียมงานถัดไปไว้ก่อนได้ นักศึกษาจะยังไม่เห็นจนกว่าจะเผยแพร่"><Link className="btn btn-quiet" to="/assignments/new">สร้างงานใหม่</Link></Invite>)}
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
