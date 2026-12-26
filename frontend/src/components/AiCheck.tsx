import { useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { toast } from '../alerts'
import { AI_GROUPS, AI_LEVELS, AI_POLICIES, AI_REVIEWS, aiWaiting, checked, compared, describeChange, explain, NOT_COMPARED, rated, styleText, traceText, unchecked, type AiCheck, type AiGroup, type AiLevel, type AiPolicy, type AiReview, type AiRow, type AiSummary } from '../ai'
import { api, errorText, type Assignment, type Language } from '../api'
import { courseTitle } from '../course'
import { LANGUAGES } from '../languages'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { useFilters } from '../useFilters'
import { usePoll } from '../usePoll'
import { StudentName } from './Avatar'
import { FilterBar, type Applied } from './FilterBar'
import { OpenRow } from './OpenRow'
import { Badge } from './Badge'
import { JudgeOffline } from './CheckView'
import { Area } from './Field'
import { FormDialog } from './FormDialog'
import { PagedList } from './PagedList'
import { EmptyState, ErrorState, Loading } from './States'

export const AI_TITLE = 'การใช้ AI'

/** สิ่งที่พบเป็นป้าย สิ่งที่ไม่พบเป็นตัวจาง แถวที่ควรดูจึงเห็นได้ทันที */
export function TraceCell({ item }: { item: AiRow }) {
  const text = traceText(item.traces, item.outcome)
  return item.traces > 0 ? <Badge tone={item.policy === 'allowed' ? 'plain' : 'warn'} icon="bi-chat-left-text">{text}</Badge> : <span className="nothing">{text}</span>
}
export function StyleCell({ item }: { item: AiRow }) {
  const text = styleText(item.style, item.outcome, item.language)
  if (item.style.state === 'changed') return <Badge tone={item.policy === 'allowed' ? 'plain' : 'warn'} icon="bi-shuffle">{text}</Badge>
  if (compared(item.style)) return <span className="nothing">{text}</span>
  return <span className="nothing" title={text}>{NOT_COMPARED}<span className="visually-hidden">{text.slice(NOT_COMPARED.length)}</span></span>
}
export const WhyNotCompared = () => <p className="form-text">“{NOT_COMPARED}” ส่วนใหญ่เพราะนักศึกษามีงานก่อนหน้าในภาษาเดียวกันไม่ถึง 3 งาน หรือโค้ดสั้นเกินไป เปิดดูโค้ดเพื่อดูเหตุผลของแต่ละคน</p>

/** มีตัวเลขเมื่อมีภาษาที่วัดแล้วแม่นพอเท่านั้น ไม่เช่นนั้นบอกเหตุผลที่ไม่มี */
export const AiNote = ({ numbers }: { numbers: boolean }) => !numbers ? (
  <div className="note mb-4"><p><b>ระบบไม่แสดงเปอร์เซ็นต์ เพราะวัดแล้วยังไม่แม่นพอ</b> เมื่อลองกับโค้ดจากแหล่งอื่น โค้ดที่คนเขียน 100 ชิ้นถูกชี้ผิดว่าเป็น AI ประมาณ 63 ถึง 70 ชิ้น หน้านี้จึงแสดงเฉพาะสิ่งที่เปิดดูในโค้ดได้ ใช้ประกอบการพูดคุย ไม่ใช่หลักฐาน และการไม่พบอะไรไม่ได้แปลว่าไม่ได้ใช้ AI ผลนี้ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น</p></div>
) : (
  <div className="note mb-4"><p><b>เป็นค่าประมาณ ไม่ใช่หลักฐาน</b> บอกว่าโค้ดคล้ายที่ AI เขียนแค่ไหน ไม่ได้บอกว่า AI เขียนกี่ส่วน โค้ดที่คนเขียนอย่างเรียบร้อยก็อาจได้ค่าสูง ผลนี้ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น</p></div>
)

/** งานที่อนุญาตให้ใช้ AI ไม่แสดงเป็นคำเตือน */
export function AiBadge({ level, policy }: { level: AiLevel; policy: AiPolicy | null }) {
  const { name, tone, icon } = AI_LEVELS[level]
  return <Badge tone={policy === 'allowed' ? 'plain' : tone} icon={icon}>{name}</Badge>
}

/** รายการที่ยังไม่มีผล */
function Pending({ item }: { item: Pick<AiRow, 'status'> }) {
  if (aiWaiting(item)) return <Badge tone="wait" icon="bi-hourglass">รอตรวจ</Badge>
  return <Badge tone="warn" icon="bi-tools">ตรวจไม่สำเร็จ</Badge>
}

/** ส่วนของผู้สอนในหน้าการส่ง */
export function AiPanel({ submissionId, assignmentId, language }: { submissionId: number; assignmentId: number; language: Language }) {
  const path = `/submissions/${submissionId}/ai-check`
  const { data, error, retry, reload } = useApi<AiCheck | null>(path)
  const policy = useApi<Assignment>(`/assignments/${assignmentId}`).data?.ai_policy ?? null
  const [reviewing, setReviewing] = useState(false)
  const [busy, setBusy] = useState(false)
  usePoll(!!data && (aiWaiting(data) || data.style.state === 'waiting'), reload)

  async function start() {
    setBusy(true)
    try {
      await api(path, { method: 'POST' })
      toast('ส่งเข้าคิวตรวจแล้ว')
      reload()
    } catch (problem) {
      toast(errorText(problem), 'error')
    }
    setBusy(false)
  }

  async function review(values: Record<string, string>) {
    await api(`${path}/review`, { method: 'PUT', body: { review: values.review, note: values.note } })
    toast('บันทึกผลการพิจารณาแล้ว')
    reload()
  }

  if (error) return <section className="panel"><h2>{AI_TITLE}</h2><ErrorState message={error} onRetry={retry} /></section>
  if (data === undefined) return <section className="panel"><h2>{AI_TITLE}</h2><Loading lines={2} /></section>
  const waiting = !!data && aiWaiting(data)
  return (
    <section className="panel ai-panel" data-aos="fade-up">
      <h2>{AI_TITLE}{data?.level && <small> (ค่าประมาณ)</small>}</h2>
      {policy && <p>{AI_POLICIES[policy].teacher}</p>}
      {data === null ? <p>การส่งนี้ยังไม่ได้ตรวจ</p>
        : waiting ? <p role="status">กำลังรอตรวจ ผลจะขึ้นเอง</p>
        : data.status === 'failed' ? <p>ตรวจไม่สำเร็จ ลองตรวจอีกครั้งได้</p>
        : data.level !== null && (
          <>
            <p className="score"><b>{Math.round(data.percent!)}%</b> <AiBadge level={data.level} policy={policy} /></p>
            <p className="form-text">เป็นค่าประมาณว่าคล้ายโค้ดที่ AI เขียน ไม่ใช่หลักฐาน และไม่มีผลต่อคะแนน</p>
            <h3>สิ่งที่มีผลต่อค่านี้</h3>
            <ul className="ai-reasons">
              {data.reasons.map((item) => <li key={item.name}><b>{item.toward === 'ai' ? 'ทำให้ค่าสูงขึ้น' : 'ทำให้ค่าต่ำลง'}</b> {explain(item)}</li>)}
            </ul>
          </>
        )}
      {data?.status === 'done' && (
        <>
          <h3>ข้อความจากการคุยกับ AI</h3>
          <p>{traceText(data.traces.length, data.outcome)}</p>
          {data.traces.length > 0 && (
            <>
              <ul className="ai-reasons">{data.traces.map((item) => <li key={`${item.file}/${item.line}`}>ไฟล์ที่ {item.file} บรรทัด {item.line} <code>{item.text}</code></li>)}</ul>
              <p className="form-text">นักศึกษาอาจเขียนถึงเรื่องนี้เอง ให้เปิดดูในโค้ด</p>
            </>
          )}
          <h3>สไตล์เทียบกับงานก่อนหน้า</h3>
          <p>{styleText(data.style, data.outcome, language)}</p>
          {data.style.changes.length > 0 && (
            <>
              <ul className="ai-reasons">{data.style.changes.map((item) => <li key={item.name}>{describeChange(item)}</li>)}</ul>
              <p className="form-text">อาจเกิดจากเปลี่ยนโปรแกรมที่ใช้เขียนหรือฝึกจนเขียนดีขึ้น</p>
            </>
          )}
          {data.traces.length === 0 && data.style.changes.length === 0 && <p className="form-text">การไม่พบอะไรไม่ได้แปลว่าไม่ได้ใช้ AI</p>}
        </>
      )}
      {data && data.review !== 'new' && (
        <dl className="facts">
          <dt>ผลการพิจารณา</dt><dd>{AI_REVIEWS[data.review]}{data.reviewer && <small className="d-block">{data.reviewer.full_name} {dateTime(data.reviewed_at!)}</small>}</dd>
          {data.note && <><dt>บันทึก</dt><dd className="plain-text">{data.note}</dd></>}
        </dl>
      )}
      <div className="buttons mt-3">
        {data && !waiting && data.status === 'done' && <button type="button" className="btn btn-quiet btn-sm" onClick={() => setReviewing(true)}>บันทึกผลการพิจารณา</button>}
        <button type="button" className="btn btn-quiet btn-sm" disabled={busy || waiting} onClick={start}>{data ? 'ตรวจการใช้ AI อีกครั้ง' : 'ตรวจการใช้ AI'}</button>
      </div>
      {reviewing && data && (
        <FormDialog title="ผลการพิจารณาเรื่อง AI" submitLabel="บันทึก" onSubmit={review} onClose={() => setReviewing(false)}>
          <p>นักศึกษาไม่เห็นบันทึกนี้ และไม่มีผลต่อคะแนน</p>
          <fieldset className="field">
            <legend>ผลการพิจารณา</legend>
            <div className="choices">
              {(Object.keys(AI_REVIEWS) as AiReview[]).map((name) => <label key={name}><input type="radio" name="review" value={name} defaultChecked={name === data.review} />{AI_REVIEWS[name]}</label>)}
            </div>
          </fieldset>
          <Area label="บันทึก" help="เช่น สิ่งที่ถามนักศึกษาและคำตอบที่ได้" name="note" rows={4} maxLength={2000} defaultValue={data.note} />
        </FormDialog>
      )}
    </section>
  )
}

/** ตัวกรองระดับและรายการ ใช้ทั้งหน้ารวมและแท็บของงาน ยอดในตัวเลือกเท่ากับรายการที่เปิด */
/** filters และ applied คือตัวกรองวิชาและงานของหน้ารวม อยู่ในแถบเดียวกับตัวกรองผล */
export function AiList({ counts, query, one, filters, applied = [], onClear }: { counts: AiSummary; query: string; one?: boolean; filters?: ReactNode; applied?: (Applied | false | '')[]; onClear?: () => void }) {
  const { get, set } = useFilters()
  const level = get('level')
  // ยังไม่มีตัวประเมินที่ผ่านเกณฑ์ก็ไม่มีคอลัมน์และตัวกรองของค่าประมาณ
  const numbers = rated(counts) > 0
  const groups = (Object.keys(AI_GROUPS) as AiGroup[]).filter((name) => numbers || !(name in AI_LEVELS || name === 'unrated'))
  const path = `/ai-checks?${query}${level ? `${query && '&'}level=${level}` : ''}`
  return (
    <>
      <FilterBar onClear={onClear} applied={[...applied, level && { label: AI_GROUPS[level as AiGroup] ?? level, clear: () => set({ level: '' }) }]}>
        {filters}
        <select className="form-select" aria-label="ระดับ" value={level} onChange={(event) => set({ level: event.target.value })}>
          <option value="">ทุกผล</option>
          {groups.map((name) => <option key={name} value={name}>{AI_GROUPS[name]} ({counts[name]} รายการ)</option>)}
        </select>
      </FilterBar>
      <PagedList<AiRow> key={path} path={path} unit="รายการ" pending={(item) => aiWaiting(item) || item.style.state === 'waiting'} empty={level
        ? <EmptyState art="search" title={level === 'traces' && checked(counts) > 0 ? 'ยังไม่พบข้อความจากการคุยกับ AI ในรายการที่ตรวจแล้ว' : 'ไม่มีรายการที่ตรงกับตัวกรองนี้'} action={<button type="button" className="btn btn-quiet" onClick={() => set({ level: '' })}>ล้างตัวกรอง</button>} />
        : <EmptyState art="done" title="ยังไม่มีการส่งที่ตรวจแล้ว">งานที่ส่งใหม่จะตรวจเองหลังให้คะแนนเสร็จ งานที่ส่งไว้ก่อนให้กดปุ่มตรวจด้านบน</EmptyState>}>
        {(items) => (
          <>
          {items.some((item) => item.status === 'done' && !compared(item.style)) && <WhyNotCompared />}
          <div className="sheet">
            <table className="rows found ai-rows">
              <thead><tr><th scope="col">นักศึกษา</th><th scope="col">{one ? 'ภาษา' : 'งาน'}</th>{numbers && <th scope="col">ค่าประมาณ</th>}<th scope="col">ข้อความจากการคุยกับ AI</th><th scope="col">สไตล์เทียบกับงานก่อนหน้า</th><th scope="col">การพิจารณา</th><th scope="col"><span className="visually-hidden">เปิดดู</span></th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <OpenRow key={item.submission_id} to={`/submissions/${item.submission_id}`}>
                    <td data-label="นักศึกษา"><StudentName student={item.student}>{item.student.student_code ?? item.student.email} กลุ่ม {item.section_name}</StudentName></td>
                    {!one && <td data-label="งาน" className="work-cell"><Link to={`/assignments/${item.assignment_id}?tab=ai`}>{item.assignment_title}</Link><small>{courseTitle(item.course_code, item.course_name)}</small><small>{LANGUAGES[item.language].name}{item.policy && ` ${AI_POLICIES[item.policy].name}`}</small></td>}
                    {one && <td data-label="ภาษา" className="language">{LANGUAGES[item.language].name}</td>}
                    {numbers && <td data-label="ค่าประมาณ">{item.level ? <><b>{Math.round(item.percent!)}%</b> <AiBadge level={item.level} policy={item.policy} /></> : 'ไม่มี'}</td>}
                    <td data-label="ข้อความจากการคุยกับ AI">{item.status !== 'done' ? <Pending item={item} /> : <TraceCell item={item} />}</td>
                    <td data-label="สไตล์เทียบกับงานก่อนหน้า" className="why-cell">{item.status === 'done' && <StyleCell item={item} />}</td>
                    <td data-label="การพิจารณา" className={one ? 'short' : undefined}>{AI_REVIEWS[item.review]}</td>
                    <td className="actions"><div><Link className="btn btn-quiet btn-sm" to={`/submissions/${item.submission_id}`}>ดูโค้ด<span className="visually-hidden">ของ {item.student.full_name} งาน {item.assignment_title}</span></Link></div></td>
                  </OpenRow>
                ))}
              </tbody>
            </table>
          </div>
          </>
        )}
      </PagedList>
    </>
  )
}

/** แท็บของงานหนึ่ง */
export function AiTab({ assignment }: { assignment: Assignment }) {
  const { data, error, status, retry, reload } = useApi<AiSummary>(`/ai-checks/summary?assignment_id=${assignment.id}`)
  const [busy, setBusy] = useState(false)
  const [asked, setAsked] = useState(0)
  const waiting = !!data && data.waiting > 0
  usePoll(waiting, reload)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading />
  const missing = unchecked(data)

  async function start() {
    setBusy(true)
    try {
      const { queued } = await api<{ queued: number }>(`/assignments/${assignment.id}/ai-checks`, { method: 'POST' })
      toast(queued ? `ส่งเข้าคิวตรวจ ${queued} รายการแล้ว` : 'ทุกรายการอยู่ในคิวแล้ว')
      setAsked((n) => n + 1)
      reload()
    } catch (problem) {
      toast(errorText(problem), 'error')
    }
    setBusy(false)
  }

  return (
    <>
      <AiNote numbers={rated(data) > 0} />
      {waiting && <JudgeOffline />}
      <section className="panel panel-bar" data-aos="fade-up" aria-label={`${AI_TITLE} ในงานนี้`}>
        <dl className="facts">
          <div><dt>ข้อกำหนดของงาน</dt><dd>{assignment.ai_policy ? AI_POLICIES[assignment.ai_policy].name : 'ยังไม่ได้กำหนด'}{assignment.can_edit && <> <Link to={`/assignments/${assignment.id}/edit?step=details`}>แก้ไข</Link></>}</dd></div>
          <div><dt>ส่งแล้ว</dt><dd>{data.submitted} คน นับครั้งล่าสุด</dd></div>
          <div><dt>ยังไม่ได้ตรวจ</dt><dd>{missing} คน</dd></div>
        </dl>
        <div className="buttons"><button type="button" className={missing > 0 ? 'btn btn-primary' : 'btn btn-quiet'} disabled={busy || data.submitted === 0 || data.waiting === data.submitted} onClick={start}>{waiting ? `รอตรวจอีก ${data.waiting} รายการ` : missing === data.submitted ? 'ตรวจทุกคน' : 'ตรวจทุกคนอีกครั้ง'}</button></div>
      </section>
      <section className="block"><AiList key={`${asked}/${data.waiting}`} counts={data} query={`assignment_id=${assignment.id}`} one /></section>
    </>
  )
}

/** ตรวจทุกงานที่ผู้ดูมีสิทธิ์เห็นในครั้งเดียว ข้ามรายการที่มีผลแล้ว */
export function AiStartAll({ counts, onStarted }: { counts: AiSummary; onStarted: () => void }) {
  const [busy, setBusy] = useState(false)
  const missing = unchecked(counts)
  async function start() {
    setBusy(true)
    try {
      const { queued } = await api<{ queued: number }>('/ai-checks', { method: 'POST' })
      toast(queued ? `ส่งเข้าคิวตรวจ ${queued} รายการแล้ว` : 'ไม่มีรายการที่ต้องตรวจแล้ว')
      onStarted()
    } catch (problem) {
      toast(errorText(problem), 'error')
    }
    setBusy(false)
  }
  return (
    <section className="panel mb-4">
      <h2>ตรวจแล้ว {checked(counts)} จาก {counts.submitted} รายการ</h2>
      <p>{counts.waiting > 0 ? `กำลังตรวจอีก ${counts.waiting} รายการ ผลจะขึ้นเอง` : missing > 0 ? `ยังไม่ได้ตรวจ ${missing} รายการจากทุกงาน` : 'ตรวจครบทุกงานแล้ว'}</p>
      {missing > 0 && <button type="button" className="btn btn-primary" disabled={busy} onClick={start}>ตรวจทุกงานที่ยังไม่ได้ตรวจ</button>}
    </section>
  )
}
