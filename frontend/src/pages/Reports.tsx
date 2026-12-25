import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { apiAll, type Assignment } from '../api'
import { useUser } from '../auth'
import { StudentName } from '../components/Avatar'
import { LateBadge, ResultBadge } from '../components/Badge'
import { Meter, ScoreBars, WorkScores, WorkShare } from '../components/Charts'
import { Exports } from '../components/Exports'
import { FilterBar } from '../components/FilterBar'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { courseTitle } from '../course'
import { points } from '../judging'
import { scored, type MyReport, type Report, type ReportRow, type State } from '../report'
import { COMPONENTS } from '../rubric'
import { NOTHING_FOUND } from '../similarity'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { useNow } from '../useNow'

const STATES: Record<State, string> = { on_time: 'ส่งตรงเวลา', late: 'ส่งช้า', missing: 'ขาดส่ง (เลยกำหนด)', not_yet: 'ยังไม่ส่ง (ยังไม่ถึงกำหนด)' }

export function Reports() {
  return useUser().role === 'student' ? <Mine /> : <Staff />
}

// ---------- ผู้สอนและผู้ดูแลระบบ ----------

function Staff() {
  const { data, error, status, retry } = useApi<Assignment[]>('/assignments', apiAll)
  const [params, setParams] = useSearchParams()
  const now = useNow()
  const works = (data ?? []).filter((item) => item.status !== 'draft' && item.opens_at && new Date(item.opens_at).getTime() <= now)
  const asked = Number(params.get('assignment'))
  const wanted = Number(params.get('course'))
  const chosen = works.find((item) => item.id === asked) ?? (asked ? undefined : works.find((item) => !wanted || item.course_id === wanted))
  const course = chosen?.course_id ?? wanted
  const courses = [...new Map(works.map((item) => [item.course_id, courseTitle(item.course_code, item.course_name)]))]
  const section = params.get('section') ?? ''

  return (
    <>
      <PageHeader title="รายงาน" description="คะแนน การส่ง และผลของแต่ละชุดทดสอบ นับจากการส่งครั้งล่าสุดของแต่ละคน" />
      {error ? <ErrorState message={error} status={status} onRetry={retry} /> : !data ? <Loading lines={8} /> : works.length === 0 ? (
        <EmptyState art="chart" title="ยังไม่มีงานให้ทำรายงาน" action={<Link className="btn btn-primary" to="/assignments">ไปหน้างาน</Link>}>รายงานจะขึ้นเมื่อมีงานที่เผยแพร่และเปิดรับแล้ว</EmptyState>
      ) : (
        <>
          <FilterBar>
            <select className="form-select plain" aria-label="วิชา" value={course} onChange={(event) => setParams({ course: event.target.value }, { replace: true })}>
              {courses.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
            <select className="form-select plain" aria-label="งาน" value={chosen?.id ?? ''} onChange={(event) => setParams({ assignment: event.target.value }, { replace: true })}>
              {!chosen && <option value="">เลือกงาน</option>}
              {works.filter((item) => item.course_id === course).map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            </select>
            {chosen && <SectionSelect assignment={chosen.id} value={section} onChange={(value) => setParams(value ? { assignment: String(chosen.id), section: value } : { assignment: String(chosen.id) }, { replace: true })} />}
          </FilterBar>
          {chosen ? <AssignmentReport key={`${chosen.id}/${section}`} assignment={chosen.id} section={section} /> : <EmptyState art="search" title="ไม่พบงานนี้ในรายงาน">งานอาจยังเป็นฉบับร่าง ยังไม่เปิดรับ หรือไม่ได้อยู่ในกลุ่มที่คุณดูแล</EmptyState>}
        </>
      )}
    </>
  )
}

function SectionSelect({ assignment, value, onChange }: { assignment: number; value: string; onChange: (value: string) => void }) {
  const { data } = useApi<Report>(`/reports/assignments/${assignment}`)
  if (!data || data.sections.length < 2) return null
  return (
    <select className="form-select" aria-label="กลุ่มเรียน" value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">ทุกกลุ่มที่ดูแล</option>
      {data.sections.map((item) => <option key={item.id} value={item.id}>กลุ่ม {item.name} ({item.term})</option>)}
    </select>
  )
}

function AssignmentReport({ assignment, section }: { assignment: number; section: string }) {
  const query = section && `section_id=${section}`
  const { data, error, status, retry } = useApi<Report>(`/reports/assignments/${assignment}${query && `?${query}`}`)
  const [state, setState] = useState('')
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  const path = `/reports/assignments/${assignment}/rows?${new URLSearchParams({ ...(section && { section_id: section }), ...(state && { state }) })}`
  const { totals, similarity } = data
  return (
    <div className="split">
      <div>
        <section className="panel">
          <h2><Link to={`/assignments/${data.assignment_id}`}>{data.assignment_title}</Link></h2>
          <WorkShare work={totals} unit="คน" />
        </section>
        <section className="block">
          <div className="section-head">
            <h2>คะแนนรายคน</h2>
            <select className="form-select w-auto" aria-label="การส่ง" value={state} onChange={(event) => setState(event.target.value)}>
              <option value="">ทุกคน ({totals.expected} คน)</option>
              <option value="submitted">ส่งแล้ว ({totals.submitted} คน)</option>
              <option value="late">ส่งช้า ({totals.late} คน)</option>
              <option value="missing">ขาดส่ง เลยกำหนดแล้ว ({totals.missing} คน)</option>
              <option value="not_yet">ยังไม่ส่ง ยังไม่ถึงกำหนด ({totals.not_yet} คน)</option>
            </select>
          </div>
          <PagedList<ReportRow> key={path} path={path} unit="คน" empty={<EmptyState art="people" title="ไม่มีนักศึกษาในรายการนี้" />}>
            {(rows) => <Rows rows={rows} maximum={data.max_score} />}
          </PagedList>
        </section>
      </div>
      <div>
        <section className="panel">
          <h2>คะแนน (เต็ม {data.max_score})</h2>
          {data.average === null ? <p className="mb-0">ยังไม่มีคะแนน</p> : (
            <>
              <dl className="figures">
                <div><dt>เฉลี่ย</dt><dd>{points(data.average)}</dd></div>
                <div><dt>สูงสุด</dt><dd>{points(data.highest!)}</dd></div>
                <div><dt>ต่ำสุด</dt><dd>{points(data.lowest!)}</dd></div>
              </dl>
              <ScoreBars counts={data.distribution} />
            </>
          )}
        </section>
        <section className="panel">
          <h2>ผลของแต่ละชุดทดสอบ</h2>
          <ul className="rates">
            {data.cases.map((item) => (
              <li key={item.position} className="meter">
                <span>ชุดที่ {item.position} ({item.is_hidden ? 'ซ่อน' : 'เปิดเผย'})<b>{item.total ? `ผ่าน ${item.passed} จาก ${item.total} คน` : 'ยังไม่มีผล'}</b></span>
                <progress max={Math.max(item.total, 1)} value={item.passed} aria-label={`ชุดที่ ${item.position} ผ่าน ${item.passed} จาก ${item.total} คน`} />
              </li>
            ))}
          </ul>
          <p className="form-text mb-0">ชุดที่เปิดเผยคือชุดที่นักศึกษาเห็นเป็นตัวอย่าง นับเฉพาะคนที่โค้ดคอมไพล์ผ่าน</p>
        </section>
        {data.components.length > 0 && (
          <section className="panel">
            <h2>คะแนนเฉลี่ยของแต่ละเกณฑ์</h2>
            <ul className="rates">
              {data.components.map((item) => <li key={item.key}><Meter label={COMPONENTS[item.key].name} value={item.percent} text={`ทำได้ ${points(item.percent)}%`} /></li>)}
            </ul>
            <p className="form-text mb-0">นับจาก {Math.max(...data.components.map((item) => item.count))} คนที่ให้คะแนนแบบแยกเกณฑ์แล้ว</p>
          </section>
        )}
        <SimilarityPanel totals={similarity} to={`/assignments/${data.assignment_id}?tab=similarity`} />
        <Exports assignmentId={assignment} sectionId={section ? Number(section) : undefined} />
      </div>
    </div>
  )
}

export function SimilarityPanel({ totals, to }: { totals: Report['similarity']; to?: string }) {
  return (
    <section className="panel">
      <h2>ความคล้ายของโค้ด</h2>
      {totals.runs === 0 ? <p className={to ? undefined : 'mb-0'}>ยังไม่ได้วิเคราะห์</p> : (
        <dl className="facts">
          <dt>คู่ที่ควรเปิดดู</dt><dd>{totals.notable ? `${totals.notable} คู่` : NOTHING_FOUND}</dd>
          <dt>คล้ายตั้งแต่ {totals.high_percent}% ในวิธีใดวิธีหนึ่ง</dt><dd>{totals.pairs} คู่ (ยังไม่พิจารณา {totals.unreviewed} คู่)</dd>
          <dt>ไฟล์เหมือนกันทุกตัวอักษร</dt><dd>{totals.identical} คู่</dd>
          <dt>อาจารย์เห็นว่าควรคุยเพิ่มเติม</dt><dd>{totals.suspected} คู่</dd>
        </dl>
      )}
      {to && <Link to={to}>{totals.runs ? 'ดูคู่ที่โค้ดคล้ายกัน' : 'ไปวิเคราะห์ความคล้าย'}</Link>}
      <p className="form-text mb-0">ใช้ประกอบการพิจารณา ไม่มีผลต่อคะแนน</p>
    </section>
  )
}

function Rows({ rows, maximum }: { rows: ReportRow[]; maximum: number }) {
  return (
    <div className="sheet">
      <table className="rows">
        <thead>
          <tr>
            <th scope="col">นักศึกษา</th>
            <th scope="col">กลุ่ม</th>
            <th scope="col">ส่งเมื่อ</th>
            <th scope="col">ผลตรวจ</th>
            <th scope="col">คะแนน</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <OpenRow key={`${row.student.id}/${row.section_name}`} to={row.submission_id ? `/submissions/${row.submission_id}` : `/students/${row.student.id}`}>
              <td data-label="นักศึกษา"><StudentName student={row.student}>{row.student.student_code ?? row.student.email}</StudentName></td>
              <td data-label="กลุ่ม">{row.section_name}</td>
              <td data-label="ส่งเมื่อ">{row.submitted_at ? <><Link to={`/submissions/${row.submission_id}`}>{dateTime(row.submitted_at)}</Link><small>ครั้งที่ {row.attempts}</small></> : STATES[row.state]}</td>
              <td data-label="ผลตรวจ">{row.status ? <><ResultBadge status={row.status} /> {row.is_late && <LateBadge />}</> : '-'}</td>
              <td data-label="คะแนน"><b>{row.score === null ? '-' : points(row.score)}</b>{row.score !== null && ` / ${maximum}`}</td>
            </OpenRow>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ---------- นักศึกษา ----------

function Mine() {
  const { data, error, status, retry } = useApi<MyReport>('/reports/mine')
  return (
    <>
      <PageHeader title="ผลของฉัน" description="ทุกงานที่เปิดให้คุณแล้ว นับจากการส่งครั้งล่าสุด" />
      {error ? <ErrorState message={error} status={status} onRetry={retry} /> : !data ? <Loading lines={8} /> : data.items.length === 0 ? <EmptyState title="ยังไม่มีงาน">เมื่ออาจารย์เปิดงาน ผลของคุณจะขึ้นที่นี่</EmptyState> : (
        <div className="split">
          <div className="sheet" data-aos="fade-up">
            <table className="rows">
              <thead>
                <tr>
                  <th scope="col">งาน</th>
                  <th scope="col">กำหนดส่ง</th>
                  <th scope="col">การส่ง</th>
                  <th scope="col">ผลตรวจ</th>
                  <th scope="col">คะแนน</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <OpenRow key={item.assignment_id} to={`/assignments/${item.assignment_id}`}>
                    <td data-label="งาน"><Link to={`/assignments/${item.assignment_id}`}>{item.title}</Link><small>{courseTitle(item.course_code, item.course_name)}</small></td>
                    <td data-label="กำหนดส่ง">{item.due_at ? dateTime(item.due_at) : 'ไม่มี'}</td>
                    <td data-label="การส่ง">{STATES[item.state]}{item.submitted_at && <small>ครั้งที่ {item.attempts} {dateTime(item.submitted_at)}</small>}</td>
                    <td data-label="ผลตรวจ">{item.status ? <ResultBadge status={item.status} /> : '-'}</td>
                    <td data-label="คะแนน"><b>{item.score === null ? '-' : points(item.score)}</b> / {item.max_score}</td>
                  </OpenRow>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <section className="panel">
              <h2>สรุป</h2>
              <WorkShare work={data.totals} unit="งาน" />
            </section>
            {scored(data.items).length > 0 && (
              <section className="panel">
                <h2>คะแนนของแต่ละงาน</h2>
                <WorkScores caption="ร้อยละของคะแนนเต็ม จากการส่งครั้งล่าสุด" items={scored(data.items)} />
              </section>
            )}
            <Exports />
          </div>
        </div>
      )}
    </>
  )
}
