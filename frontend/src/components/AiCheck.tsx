import { useState } from 'react'
import { Link } from 'react-router'
import { toast } from '../alerts'
import { describeChange, AI_GROUPS, AI_LEVELS, AI_POLICIES, AI_REVIEWS, aiWaiting, explain, rated, unrated, type AiCheck, type AiGroup, type AiLevel, type AiPolicy, type AiReview, type AiRow, type AiSummary } from '../ai'
import { api, errorText, type Assignment } from '../api'
import { courseTitle } from '../course'
import { LANGUAGES } from '../languages'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { useFilters } from '../useFilters'
import { usePoll } from '../usePoll'
import { StudentName } from './Avatar'
import { Badge } from './Badge'
import { JudgeOffline } from './CheckView'
import { Area } from './Field'
import { FormDialog } from './FormDialog'
import { PagedList } from './PagedList'
import { EmptyState, ErrorState, Loading } from './States'

export const AI_TITLE = 'การใช้ AI'

/** มีตัวเลขเมื่อมีภาษาที่วัดแล้วแม่นพอเท่านั้น ไม่เช่นนั้นบอกเหตุผลที่ไม่มี */
export const AiNote = ({ numbers }: { numbers: boolean }) => !numbers ? (
  <div className="note mb-4"><p><b>ระบบไม่แสดงเปอร์เซ็นต์ เพราะวัดแล้วยังไม่แม่นพอ</b> เมื่อลองกับโค้ดจากแหล่งอื่น โค้ดที่คนเขียน 100 ชิ้นถูกชี้ผิดว่าเป็น AI ประมาณ 63 ถึง 70 ชิ้น หน้านี้จึงแสดงเฉพาะสิ่งที่เปิดดูในโค้ดได้ ใช้ประกอบการพูดคุย ไม่ใช่หลักฐาน ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น</p></div>
) : (
  <div className="note mb-4"><p><b>เป็นค่าประมาณ ไม่ใช่หลักฐาน</b> บอกว่าโค้ดคล้ายที่ AI เขียนแค่ไหน ไม่ได้บอกว่า AI เขียนกี่ส่วน โค้ดที่คนเขียนอย่างเรียบร้อยก็อาจได้ค่าสูง ผลนี้ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น</p></div>
)

/** งานที่อนุญาตให้ใช้ AI ไม่แสดงเป็นคำเตือน */
export function AiBadge({ level, policy }: { level: AiLevel; policy: AiPolicy | null }) {
  const { name, tone, icon } = AI_LEVELS[level]
  return <Badge tone={policy === 'allowed' ? 'plain' : tone} icon={icon}>{name}</Badge>
}

function Result({ item }: { item: Pick<AiRow, 'status' | 'level' | 'outcome' | 'policy'> }) {
  if (aiWaiting(item)) return <Badge tone="wait" icon="bi-hourglass">รอประเมิน</Badge>
  if (item.status === 'failed') return <Badge tone="warn" icon="bi-tools">ประเมินไม่สำเร็จ</Badge>
  return item.level ? <AiBadge level={item.level} policy={item.policy} /> : <>{unrated(item.outcome)}</>
}

/** ส่วนของผู้สอนในหน้าการส่ง */
export function AiPanel({ submissionId, assignmentId }: { submissionId: number; assignmentId: number }) {
  const path = `/submissions/${submissionId}/ai-check`
  const { data, error, retry, reload } = useApi<AiCheck | null>(path)
  const policy = useApi<Assignment>(`/assignments/${assignmentId}`).data?.ai_policy ?? null
  const [reviewing, setReviewing] = useState(false)
  const [busy, setBusy] = useState(false)
  usePoll(!!data && aiWaiting(data), reload)

  async function start() {
    setBusy(true)
    try {
      await api(path, { method: 'POST' })
      toast('ส่งเข้าคิวประเมินแล้ว')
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
      {data === null ? <p>ยังไม่ได้ประเมินการส่งนี้</p>
        : waiting ? <p role="status">กำลังรอประเมิน ผลจะขึ้นเอง</p>
        : data.status === 'failed' ? <p>ประเมินไม่สำเร็จ ลองประเมินใหม่ได้</p>
        : data.level === null ? <p><b>{unrated(data.outcome)}</b> เป็นเปอร์เซ็นต์ ดูเฉพาะสิ่งที่พบในโค้ดด้านล่าง</p>
        : (
          <>
            <p className="score"><b>{Math.round(data.percent!)}%</b> <AiBadge level={data.level} policy={policy} /></p>
            <p className="form-text">เป็นค่าประมาณว่าคล้ายโค้ดที่ AI เขียน ไม่ใช่หลักฐาน และไม่มีผลต่อคะแนน</p>
            <h3>สิ่งที่มีผลต่อค่านี้</h3>
            <ul className="ai-reasons">
              {data.reasons.map((item) => <li key={item.name}><b>{item.toward === 'ai' ? 'ทำให้ค่าสูงขึ้น' : 'ทำให้ค่าต่ำลง'}</b> {explain(item)}</li>)}
            </ul>
          </>
        )}
      {data?.status === 'done' && data.traces.length === 0 && <p>ไม่พบข้อความที่หลงเหลือจากการคุยกับ AI</p>}
      {data && !waiting && data.traces.length > 0 && (
        <>
          <h3>ข้อความที่อาจหลงเหลือจากการคุยกับ AI</h3>
          <ul className="ai-reasons">{data.traces.map((item) => <li key={`${item.file}/${item.line}`}>ไฟล์ที่ {item.file} บรรทัด {item.line} <code>{item.text}</code></li>)}</ul>
          <p className="form-text">พบข้อความเท่านั้น นักศึกษาอาจเขียนถึงเรื่องนี้เอง ให้เปิดดูในโค้ด</p>
        </>
      )}
      {data?.status === 'done' && data.changes.length > 0 && (
        <>
          <h3>เขียนต่างจากงานก่อนหน้า</h3>
          <ul className="ai-reasons">{data.changes.map((item) => <li key={item.name}>{describeChange(item)}</li>)}</ul>
          <p className="form-text">เทียบกับ {data.earlier} งานก่อนหน้าของนักศึกษาคนนี้ อาจเกิดจากเปลี่ยนโปรแกรมที่ใช้เขียนหรือฝึกจนเขียนดีขึ้น</p>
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
        <button type="button" className="btn btn-quiet btn-sm" disabled={busy || waiting} onClick={start}>{data ? 'ประเมินใหม่' : 'ประเมิน'}</button>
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
export function AiList({ counts, query, one }: { counts: AiSummary; query: string; one?: boolean }) {
  const { get, set } = useFilters()
  const level = get('level')
  // ไม่เสนอระดับที่ไม่มีทางมีรายการ
  const groups = (Object.keys(AI_GROUPS) as AiGroup[]).filter((name) => rated(counts) > 0 || !(name in AI_LEVELS))
  const path = `/ai-checks?${query}${level ? `${query && '&'}level=${level}` : ''}`
  return (
    <>
      <div className="filter">
        <select className="form-select" aria-label="ระดับ" value={level} onChange={(event) => set({ level: event.target.value })}>
          <option value="">ทุกผล</option>
          {groups.map((name) => <option key={name} value={name}>{AI_GROUPS[name]} ({counts[name]} รายการ)</option>)}
        </select>
      </div>
      <PagedList<AiRow> key={path} path={path} unit="รายการ" pending={aiWaiting} empty={level
        ? <EmptyState art="search" title="ไม่มีรายการที่ตรงกับตัวกรองนี้" action={<button type="button" className="btn btn-quiet" onClick={() => set({ level: '' })}>ล้างตัวกรอง</button>} />
        : <EmptyState art="done" title="ยังไม่มีการส่งที่ประเมินแล้ว">งานที่ส่งใหม่จะประเมินเองหลังตรวจเสร็จ งานที่ส่งไว้ก่อนให้เปิดแท็บ {AI_TITLE} ของงาน แล้วกดประเมินทุกคน</EmptyState>}>
        {(items) => (
          <div className="sheet">
            <table className="rows found">
              <thead><tr><th scope="col">นักศึกษา</th>{!one && <th scope="col">งาน</th>}<th scope="col">ค่าประมาณ</th><th scope="col">ผล</th><th scope="col">การพิจารณา</th><th scope="col"><span className="visually-hidden">เปิดดู</span></th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.submission_id}>
                    <td data-label="นักศึกษา"><StudentName student={item.student}>{item.student.student_code ?? item.student.email} กลุ่ม {item.section_name}</StudentName></td>
                    {!one && <td data-label="งาน"><Link to={`/assignments/${item.assignment_id}?tab=ai`}>{item.assignment_title}</Link><small>{courseTitle(item.course_code, item.course_name)}</small></td>}
                    <td data-label="ค่าประมาณ"><b>{item.level ? `${Math.round(item.percent!)}%` : '-'}</b><small>{LANGUAGES[item.language].name}</small></td>
                    <td data-label="ผล"><Result item={item} />{item.traces > 0 && <small>พบข้อความที่อาจหลงเหลือจาก AI {item.traces} แห่ง</small>}{!one && item.policy && <small>{AI_POLICIES[item.policy].name}</small>}</td>
                    <td data-label="การพิจารณา">{AI_REVIEWS[item.review]}</td>
                    <td className="actions"><div><Link className="btn btn-quiet btn-sm" to={`/submissions/${item.submission_id}`}>ดูโค้ด<span className="visually-hidden">ของ {item.student.full_name} งาน {item.assignment_title}</span></Link></div></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
  const missing = data.submitted - rated(data) - data.unrated - data.waiting

  async function start() {
    setBusy(true)
    try {
      const { queued } = await api<{ queued: number }>(`/assignments/${assignment.id}/ai-checks`, { method: 'POST' })
      toast(queued ? `ส่งเข้าคิวประเมิน ${queued} รายการแล้ว` : 'ทุกรายการอยู่ในคิวแล้ว')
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
      <section className="panel" data-aos="fade-up">
        <h2>{AI_TITLE} ในงานนี้</h2>
        <dl className="facts">
          <dt>ข้อกำหนดของงาน</dt><dd>{assignment.ai_policy ? AI_POLICIES[assignment.ai_policy].name : 'ยังไม่ได้กำหนด'}{assignment.can_edit && <> <Link to={`/assignments/${assignment.id}/edit?step=details`}>แก้ไข</Link></>}</dd>
          <dt>ส่งแล้ว</dt><dd>{data.submitted} คน นับครั้งล่าสุด</dd>
          <dt>ยังไม่ได้ประเมิน</dt><dd>{missing} คน</dd>
        </dl>
        <div className="buttons mt-4"><button type="button" className="btn btn-primary" disabled={busy || data.submitted === 0 || data.waiting === data.submitted} onClick={start}>{waiting ? `รอประเมินอีก ${data.waiting} รายการ` : missing === data.submitted ? 'ประเมินทุกคน' : 'ประเมินทุกคนใหม่'}</button></div>
      </section>
      <section className="block"><AiList key={`${asked}/${data.waiting}`} counts={data} query={`assignment_id=${assignment.id}`} one /></section>
    </>
  )
}
