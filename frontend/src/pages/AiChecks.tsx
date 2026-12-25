import { rated, type AiCounts, type AiSummary } from '../ai'
import { AI_TITLE, AiList, AiNote, AiStartAll } from '../components/AiCheck'
import { JudgeOffline } from '../components/CheckView'
import { PageHeader } from '../components/PageHeader'
import { ErrorState, Loading } from '../components/States'
import { courseTitle } from '../course'
import { useApi } from '../useApi'
import { useFilters } from '../useFilters'
import { usePoll } from '../usePoll'

/** ผลของทุกงานที่ผู้ดูมีสิทธิ์เห็น ยอดเดียวกับการ์ดในหน้าภาพรวม */
export function AiChecks() {
  const { get, set } = useFilters()
  const { data, error, status, retry, reload } = useApi<AiSummary>('/ai-checks/summary')
  usePoll(!!data && data.waiting > 0, reload)
  const [course, assignment] = [get('course'), get('assignment')]
  const all = data?.assignments ?? []
  const works = all.filter((item) => !course || String(item.course_id) === course)
  const chosen = works.filter((item) => !assignment || String(item.assignment_id) === assignment)
  const sum = (name: keyof AiCounts) => chosen.reduce((total, item) => total + item[name], 0)
  const query = new URLSearchParams()
  if (course) query.set('course_id', course)
  if (assignment) query.set('assignment_id', assignment)

  return (
    <>
      <PageHeader title={AI_TITLE} description="รวมจากทุกงาน นับการส่งครั้งล่าสุดของแต่ละคนในแต่ละงาน" crumbs={[{ to: '/assignments', label: 'งาน' }]} />
      {error ? <ErrorState message={error} status={status} onRetry={retry} /> : !data ? <Loading lines={8} /> : (
        <>
          <AiNote numbers={rated(data) > 0} />
          {data.waiting > 0 && <JudgeOffline />}
          <AiStartAll counts={data} onStarted={reload} />
          <AiList
            key={data.waiting}
            applied={[
              course && { label: works[0] ? courseTitle(works[0].course_code, works[0].course_name) : 'วิชาที่เลือก', clear: () => set({ course: '' }) },
              assignment && { label: chosen[0]?.title ?? 'งานที่เลือก', clear: () => set({ assignment: '' }) },
            ]}
            onClear={() => set({ course: '', assignment: '', level: '' })}
            filters={<>
              <select className="form-select" aria-label="รายวิชา" value={course} onChange={(event) => set({ course: event.target.value, assignment: '' })}>
                <option value="">ทุกวิชา</option>
                {[...new Map(all.map((item) => [item.course_id, courseTitle(item.course_code, item.course_name)]))].map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
              <select className="form-select" aria-label="งาน" value={assignment} onChange={(event) => set({ assignment: event.target.value })}>
                <option value="">ทุกงาน</option>
                {works.map((item) => <option key={item.assignment_id} value={item.assignment_id}>{item.title}</option>)}
              </select>
            </>}
            counts={{ assignments: chosen, submitted: sum('submitted'), high: sum('high'), some: sum('some'), low: sum('low'), unrated: sum('unrated'), waiting: sum('waiting'), traces: sum('traces'), untraced: sum('untraced') }}
            query={query.toString()}
          />
        </>
      )}
    </>
  )
}
