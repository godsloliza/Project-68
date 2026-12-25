import { useCallback } from 'react'
import { StudentName } from '../components/Avatar'
import { FilterBar } from '../components/FilterBar'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { EmptyState } from '../components/States'
import type { StudentRow } from '../report'
import { useFilters } from '../useFilters'

/** ทุกคนในกลุ่มที่ผู้ดูมีสิทธิ์เห็น ยอดเดียวกับการ์ดในหน้าภาพรวม */
export function Students() {
  const { get, set } = useFilters()
  const search = useCallback((q: string) => set({ q }), [set])
  const query = new URLSearchParams()
  if (get('q')) query.set('search', get('q'))
  if (get('sent')) query.set('sent', get('sent'))
  const path = `/students?${query}`
  return (
    <>
      <PageHeader title="นักศึกษา" description="ทุกคนในกลุ่มเรียนที่คุณดูแล นับจากการส่งครั้งล่าสุดของแต่ละงานที่เปิดแล้ว" crumbs={[{ to: '/courses', label: 'รายวิชา' }]} />
      <FilterBar
        applied={[get('q') && { label: `ค้นหา “${get('q')}”`, clear: () => search('') }, get('sent') && { label: get('sent') === 'true' ? 'ส่งงานแล้ว' : 'ยังไม่เคยส่งงาน', clear: () => set({ sent: '' }) }]}
        onClear={() => set({ q: '', sent: '' })}
      >
        <SearchBox label="ค้นหาชื่อ อีเมล หรือรหัสนักศึกษา" onSearch={search} value={get('q')} />
        <select className="form-select" aria-label="การส่งงาน" value={get('sent')} onChange={(event) => set({ sent: event.target.value })}>
          <option value="">ทุกคน</option>
          <option value="true">ส่งงานแล้วอย่างน้อย 1 งาน</option>
          <option value="false">ยังไม่เคยส่งงาน</option>
        </select>
      </FilterBar>
      <PagedList<StudentRow> key={path} path={path} unit="คน" empty={<EmptyState art="people" title={query.size ? 'ไม่พบนักศึกษาที่ตรงกับตัวกรองนี้' : 'ยังไม่มีนักศึกษาในกลุ่มที่คุณดูแล'} />}>
        {(items) => (
          <div className="sheet">
            <table className="rows">
              <thead><tr><th scope="col">นักศึกษา</th><th scope="col">ส่งแล้ว</th><th scope="col">ผ่านทุกชุดทดสอบ</th><th scope="col">คะแนนเฉลี่ย</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <OpenRow key={item.student.id} to={`/students/${item.student.id}`}>
                    <td data-label="นักศึกษา"><StudentName student={item.student}>{item.student.student_code ?? item.student.email}</StudentName></td>
                    <td data-label="ส่งแล้ว">{item.expected ? `${item.submitted} จาก ${item.expected} งาน` : 'ยังไม่มีงานที่เปิด'}</td>
                    <td data-label="ผ่านทุกชุดทดสอบ">{item.passed} งาน</td>
                    <td data-label="คะแนนเฉลี่ย">{item.average_percent === null ? 'ยังไม่มีคะแนน' : <b>{Math.round(item.average_percent)}%</b>}</td>
                  </OpenRow>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </PagedList>
    </>
  )
}
