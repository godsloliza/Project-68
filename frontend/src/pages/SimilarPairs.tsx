import { Link } from 'react-router'
import { StudentName } from '../components/Avatar'
import { FilterBar } from '../components/FilterBar'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { LevelBadge, SignalNote } from '../components/Similarity'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { courseTitle } from '../course'
import { LANGUAGES } from '../languages'
import { LEVELS, nameOf, NOTABLE, NOTHING_FOUND, reasons, similar, structure, type FoundLevel, type FoundPair, type FoundSummary, type Member } from '../similarity'
import { useApi } from '../useApi'
import { useFilters } from '../useFilters'

const NAMES: Record<FoundLevel, string> = {
  check: LEVELS.check.name,
  some: LEVELS.some.name,
  unrated: 'ยังไม่จัดระดับ',
  basic: LEVELS.basic.name,
  none: LEVELS.none.name,
}

/** คู่ที่โค้ดคล้ายกันจากทุกงานที่ผู้ดูมีสิทธิ์เห็น ยอดเดียวกับการ์ดในหน้าภาพรวม */
export function SimilarPairs() {
  const { get, set } = useFilters()
  const { data, error, status, retry } = useApi<FoundSummary>('/similarity/summary')
  const [course, assignment, level] = [get('course'), get('assignment'), get('level')]

  const all = data?.assignments ?? []
  const works = all.filter((item) => !course || String(item.course_id) === course)
  const chosen = works.filter((item) => !assignment || String(item.assignment_id) === assignment)
  const count = (names: FoundLevel[], items = chosen) => items.reduce((sum, item) => sum + names.reduce((part, name) => part + item.levels[name], 0), 0)
  const old = count(['unrated'])
  const query = new URLSearchParams()
  if (course) query.set('course_id', course)
  if (assignment) query.set('assignment_id', assignment)
  if (level) query.set('level', level)
  const path = `/similarity/pairs?${query}`

  return (
    <>
      <PageHeader
        title="คู่ที่โค้ดคล้ายกัน"
        description="รวมจากทุกงาน ใช้ผลวิเคราะห์ล่าสุดของแต่ละงานและภาษา ซึ่งเทียบโค้ดครั้งล่าสุดของแต่ละคน"
        crumbs={[{ to: '/assignments', label: 'งาน' }]}
      />
      {error ? <ErrorState message={error} status={status} onRetry={retry} /> : !data ? <Loading lines={8} /> : data.runs === 0 ? (
        <EmptyState art="compare" title="ยังไม่ได้วิเคราะห์ความคล้าย" action={<Link className="btn btn-primary" to="/assignments">ไปหน้างาน</Link>}>
          เปิดงานที่มีคนส่งแล้วอย่างน้อยสองคน ไปที่แท็บความคล้ายของโค้ด แล้วกดวิเคราะห์
        </EmptyState>
      ) : (
        <>
          <SignalNote />
          <FilterBar
            applied={[
              course && { label: works[0] ? courseTitle(works[0].course_code, works[0].course_name) : 'วิชาที่เลือก', clear: () => set({ course: '' }) },
              assignment && { label: chosen[0]?.title ?? 'งานที่เลือก', clear: () => set({ assignment: '' }) },
              level && { label: NAMES[level as FoundLevel] ?? level, clear: () => set({ level: '' }) },
            ]}
            onClear={() => set({ course: '', assignment: '', level: '' })}
          >
            <select className="form-select" aria-label="รายวิชา" value={course} onChange={(event) => set({ course: event.target.value, assignment: '' })}>
              <option value="">ทุกวิชา</option>
              {[...new Map(all.map((item) => [item.course_id, courseTitle(item.course_code, item.course_name)]))].map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
            <select className="form-select" aria-label="งาน" value={assignment} onChange={(event) => set({ assignment: event.target.value })}>
              <option value="">ทุกงาน</option>
              {works.map((item) => <option key={item.assignment_id} value={item.assignment_id}>{item.title} ({count(NOTABLE, [item])} คู่)</option>)}
            </select>
            <select className="form-select" aria-label="ระดับ" value={level} onChange={(event) => set({ level: event.target.value })}>
              <option value="">คู่ที่ควรเปิดดู ({count(NOTABLE)} คู่)</option>
              {(Object.keys(NAMES) as FoundLevel[]).map((name) => <option key={name} value={name}>{NAMES[name]} ({count([name])} คู่)</option>)}
            </select>
          </FilterBar>
          {old > 0 && (!level || level === 'unrated') && (
            <div className="note mb-4"><p>
              <b>{old} คู่ยังไม่จัดระดับ</b> เพราะวิเคราะห์ไว้ก่อนมีการจัดระดับ รายการนี้จึงรวมทุกคู่ที่คล้ายกันตั้งแต่ {data.high_percent}% และอาจมีคู่ที่เหมือนกันเพียงเพราะโจทย์ง่าย เปิดงานแล้ววิเคราะห์ใหม่เพื่อดูระดับและเหตุผล
            </p></div>
          )}
          <PagedList<FoundPair> key={path} path={path} unit="คู่" empty={level || course || assignment
            ? <EmptyState art="search" title={level ? 'ไม่มีคู่ที่ตรงกับตัวกรองนี้' : NOTHING_FOUND} action={<button type="button" className="btn btn-quiet" onClick={() => set({ course: '', assignment: '', level: '' })}>ล้างตัวกรอง</button>} />
            : <EmptyState art="done" title={NOTHING_FOUND} />}>
            {(items) => <Table items={items} />}
          </PagedList>
        </>
      )}
    </>
  )
}

function Person({ member }: { member: Member }) {
  return member.student
    ? <StudentName student={member.student}>{member.student.student_code ?? member.student.email} กลุ่ม {member.section_name}</StudentName>
    : <span>{nameOf(member)}{member.section_name && <small>กลุ่ม {member.section_name}</small>}</span>
}

function Table({ items }: { items: FoundPair[] }) {
  return (
    <div className="sheet">
      <table className="rows found">
        <thead>
          <tr>
            <th scope="col">นักศึกษาสองคน</th>
            <th scope="col">งาน</th>
            <th scope="col">ความคล้าย</th>
            <th scope="col">ระดับและเหตุผล</th>
            <th scope="col"><span className="visually-hidden">เปิดดู</span></th>
          </tr>
        </thead>
        <tbody>
          {items.map((pair) => (
            <OpenRow key={pair.id} to={`/similarity/pairs/${pair.id}`}>
              <td data-label="นักศึกษา" className="pair"><div><Person member={pair.first} /></div><div><Person member={pair.second} /></div></td>
              <td data-label="งาน"><Link to={`/assignments/${pair.assignment_id}?tab=similarity`}>{pair.assignment_title}</Link><small>{courseTitle(pair.course_code, pair.course_name)}</small><small>{LANGUAGES[pair.language].name}</small></td>
              <td data-label="ความคล้าย" className="percents"><span>ลำดับคำสั่ง <b>{similar(pair, 'average')}</b></span><span>โครงสร้าง <b>{structure(pair)}</b></span></td>
              <td data-label="ระดับและเหตุผล" className="why-cell"><LevelBadge level={pair.level} />{reasons(pair).slice(0, 2).map((text) => <small key={text}>{text}</small>)}</td>
              <td className="actions"><div><Link className="btn btn-quiet btn-sm" to={`/similarity/pairs/${pair.id}`}>เทียบโค้ด<span className="visually-hidden">ของ {nameOf(pair.first)} กับ {nameOf(pair.second)} งาน {pair.assignment_title}</span></Link></div></td>
            </OpenRow>
          ))}
        </tbody>
      </table>
    </div>
  )
}
