import { Link } from 'react-router'
import type { Submission } from '../api'
import { useUser } from '../auth'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { EmptyState } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { isPending } from '../judging'
import { useFilters } from '../useFilters'

/** ค่าเดียวกับยอดในหน้าภาพรวม นับครั้งล่าสุดของแต่ละคนในแต่ละงาน */
const STATES = {
  submitted: 'ส่งแล้วทั้งหมด',
  late: 'ส่งช้า',
  passed: 'ผ่านทุกชุดทดสอบ',
  failed: 'ยังไม่ผ่านทุกชุดทดสอบ',
  waiting: 'รอตรวจ',
  error: 'ระบบตรวจไม่สำเร็จ',
  outdated: 'ควรตรวจซ้ำ เกณฑ์เปลี่ยนแล้ว',
}

export function Submissions() {
  const student = useUser().role === 'student'
  const { get, set } = useFilters()
  const state = get('state')
  const path = state ? `/submissions?state=${encodeURIComponent(state)}` : '/submissions'
  return (
    <>
      <PageHeader title={student ? 'ประวัติการส่ง' : 'การส่งงานของนักศึกษา'} description={state ? 'นับเฉพาะการส่งครั้งล่าสุดของแต่ละคนในแต่ละงาน' : student ? 'โค้ดทุกครั้งที่เคยส่ง ครั้งใหม่อยู่บนสุด' : 'การส่งทุกครั้งในกลุ่มที่คุณดูแล ครั้งใหม่อยู่บนสุด'} />
      <FilterBar applied={[state && { label: STATES[state as keyof typeof STATES] ?? state, clear: () => set({ state: '' }) }]}>
        <select className="form-select" aria-label="สถานะ" value={state} onChange={(event) => set({ state: event.target.value })}>
          <option value="">การส่งทุกครั้ง</option>
          <optgroup label="เฉพาะครั้งล่าสุดของแต่ละงาน">
            {Object.entries(STATES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </optgroup>
        </select>
      </FilterBar>
      <PagedList<Submission>
        key={path}
        path={path}
        unit="รายการ"
        pending={isPending}
        empty={state ? (
          <EmptyState art="search" title="ไม่มีการส่งในสถานะนี้" action={<button type="button" className="btn btn-quiet" onClick={() => set({ state: '' })}>ดูการส่งทุกครั้ง</button>} />
        ) : (
          <EmptyState title={student ? 'ยังไม่เคยส่งโค้ด' : 'ยังไม่มีการส่ง'} action={<Link className="btn btn-primary" to="/assignments">ไปหน้างาน</Link>}>
            {student ? 'เปิดงานที่ต้องส่ง แล้วกดส่งโค้ด' : 'โค้ดจะขึ้นที่นี่เมื่อนักศึกษาเริ่มส่งงาน'}
          </EmptyState>
        )}
      >
        {(items) => <SubmissionLedger items={items} showStudent={!student} />}
      </PagedList>
    </>
  )
}
