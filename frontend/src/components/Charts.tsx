import type { CSSProperties } from 'react'
import { Link } from 'react-router'
import { scoreRange, type Work } from '../report'
import { COMPONENT_KEYS, COMPONENTS, type Rubric } from '../rubric'

export type Pick = 'submitted' | 'late' | 'missing' | 'not_yet'

interface Part {
  key: string
  label: string
  value: number
  /** รายการที่มีจำนวนเท่ากับค่านี้ */
  to?: string
}

/** แท่งเดียวแบ่งส่วน ตัวเลขและชื่ออยู่ใต้แท่งเสมอ จึงไม่ต้องอ่านจากสี */
function Split({ title, parts, unit }: { title: string; parts: Part[]; unit: string }) {
  return (
    <figure className="share">
      <figcaption>{title}</figcaption>
      <div className="share-bar" aria-hidden="true">
        {parts.filter((part) => part.value > 0).map((part) => <i key={part.key} className={`c-${part.key}`} style={{ flexGrow: part.value }} title={`${part.label} ${part.value} ${unit}`} />)}
      </div>
      <dl>
        {parts.map((part) => <div key={part.key}><dt><i className={`c-${part.key}`} aria-hidden="true" />{part.to ? <Link to={part.to}>{part.label}</Link> : part.label}</dt><dd>{part.value.toLocaleString('th-TH')}</dd></div>)}
      </dl>
    </figure>
  )
}

const TITLES: Record<string, string> = { รายการ: 'งานที่นักศึกษาต้องส่งรวม', คน: 'นักศึกษาที่ต้องส่ง', งาน: 'งานที่เปิดให้แล้ว' }

/** unit คือสิ่งที่นับ เช่น "คน" ในรายงานของงานเดียว หรือ "งาน" ของนักศึกษา linked ใช้เมื่อยอดตรงกับรายการในหน้าการส่ง */
export function WorkShare({ work, unit, linked }: { work: Work; unit: string; linked?: boolean }) {
  const to = (state: string) => (linked ? `/submissions?state=${state}` : undefined)
  if (work.expected === 0) return <p className="mb-0">ยังไม่มีงานที่เปิดให้นักศึกษา</p>
  return (
    <>
      <Split title={`${TITLES[unit]} ${work.expected.toLocaleString('th-TH')} ${unit}`} unit={unit} parts={[
        { key: 'on_time', label: 'ส่งตรงเวลา', value: work.submitted - work.late },
        { key: 'late', label: 'ส่งช้า', value: work.late, to: to('late') },
        { key: 'missing', label: 'ขาดส่ง เลยกำหนดแล้ว', value: work.missing },
        { key: 'not_yet', label: 'ยังไม่ส่ง ยังไม่ถึงกำหนด', value: work.not_yet },
      ]} />
      {work.submitted > 0 && (
        <Split title={`ผลตรวจครั้งล่าสุดของ ${work.submitted.toLocaleString('th-TH')} ${unit}ที่ส่งแล้ว`} unit={unit} parts={[
          { key: 'passed', label: 'ผ่านทุกชุดทดสอบ', value: work.passed, to: to('passed') },
          { key: 'failed', label: 'ยังไม่ผ่านทุกชุด', value: work.failed, to: to('failed') },
          { key: 'waiting', label: 'รอตรวจ', value: work.waiting, to: to('waiting') },
        ]} />
      )}
    </>
  )
}

/** แท่งแนวตั้งชุดเดียว ค่าอยู่บนแท่ง ชี้หรือแตะเพื่อดูชื่อเต็ม */
export function Bars({ items, caption, unit }: { items: { label: string; full: string; value: number }[]; caption: string; unit: string }) {
  const most = Math.max(...items.map((item) => item.value), 1)
  return (
    <figure className="bars">
      <ul style={{ '--n': items.length } as CSSProperties}>
        {items.map((item) => (
          <li key={item.full} title={`${item.full}: ${item.value} ${unit}`}>
            <b aria-hidden="true">{item.value || ''}</b>
            <i style={{ height: `${item.value ? Math.max((item.value / most) * 100, 2) : 0}%` }} aria-hidden="true" />
            <span className="tick" aria-hidden="true">{item.label}</span>
            <span className="visually-hidden">{item.full} {item.value} {unit}</span>
          </li>
        ))}
      </ul>
      <figcaption>{caption}</figcaption>
    </figure>
  )
}

/** แท่งแนวนอนของค่าเดียว ชื่อและค่าอยู่เหนือแท่งเสมอ */
export function Meter({ label, text, value }: { label: string; text: string; value: number }) {
  return (
    <div className="meter">
      <span><b>{label}</b><span>{text}</span></span>
      <progress max={100} value={value} aria-label={label} aria-valuetext={text} />
    </div>
  )
}

/** คะแนนเป็นร้อยละของงานละหนึ่งแท่ง ชื่องานเปิดไปหน้างานได้ */
export function WorkScores({ items, caption }: { items: { id: number; title: string; percent: number; note: string }[]; caption: string }) {
  return (
    <figure className="work-scores">
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <Link to={`/assignments/${item.id}`}>{item.title}</Link>
            <b>{Math.round(item.percent)}%<small>{item.note}</small></b>
            <span className="track" aria-hidden="true"><i style={{ width: `${item.percent}%` }} /></span>
          </li>
        ))}
      </ul>
      <figcaption>{caption}</figcaption>
    </figure>
  )
}

/** สัดส่วนน้ำหนักของแต่ละเกณฑ์ */
export const WeightBar = ({ weights }: { weights: Rubric['weights'] }) => (
  <Split title="สัดส่วนของคะแนนเต็ม" unit="%" parts={COMPONENT_KEYS.map((key) => ({ key, label: COMPONENTS[key].name, value: weights[key] || 0 }))} />
)

const RANGES = Array.from({ length: 10 }, (_, step) => ({ label: scoreRange(step), full: step === 9 ? '90 ถึง 100%' : `${step * 10} ถึงน้อยกว่า ${step * 10 + 10}%` }))

export const ScoreBars = ({ counts }: { counts: number[] }) => (
  <Bars items={RANGES.map((range, step) => ({ ...range, value: counts[step] }))} unit="คน" caption="แกนนอนคือคะแนนเป็นร้อยละของคะแนนเต็ม ตัวเลขบนแท่งคือจำนวนคน" />
)
