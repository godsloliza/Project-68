import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Count } from './Motion'
import { OpenRow } from './OpenRow'
import { Crumbs } from './PageHeader'

interface Props {
  headline: ReactNode
  detail?: ReactNode
  action?: ReactNode
  /** ภาพข้อมูลด้านขวา */
  children?: ReactNode
}

/** แถบเปิดของหน้าภาพรวม บอกเรื่องสำคัญที่สุดตอนนี้หนึ่งเรื่อง */
export function Console({ headline, detail, action, children }: Props) {
  return (
    <header className="console">
      <Crumbs title="ภาพรวม" />
      <div className="console-text">
        <h1>ภาพรวม</h1>
        <p className="headline">{headline}</p>
        {detail && <p>{detail}</p>}
        {action && <div className="buttons">{action}</div>}
      </div>
      {children && <div className="console-side">{children}</div>}
    </header>
  )
}

export interface Tile {
  label: string
  value: number | string
  /** หน่วยของตัวเลข เช่น คน หรือ คู่ */
  unit?: string
  /** บอกว่านับอะไร เมื่อชื่อการ์ดบอกไม่หมด */
  note?: string
  icon: string
  /** ไปหารายการที่มีจำนวนเท่ากับตัวเลขนี้ ไม่ใส่เมื่อไม่มีรายการให้เปิด */
  to?: string
  /** ต้องสนใจเมื่อมากกว่าศูนย์ */
  alert?: boolean
}

/** flat ใช้เมื่อไม่ได้อยู่ใต้แถบเปิดของหน้าภาพรวม */
export function Tiles({ items, flat }: { items: Tile[]; flat?: boolean }) {
  return (
    <dl className={flat ? 'tiles flat' : 'tiles'}>
      {items.map(({ label, value, unit, note, icon, to, alert }) => {
        const shown = typeof value === 'number' ? <Count value={value} /> : value
        return (
          <div key={label} className={alert && value ? 'tile alert-tile' : 'tile'}>
            <dt><i className={`bi ${icon}`} aria-hidden="true" />{to ? <Link to={to}>{label}</Link> : label}{to && <i className="bi bi-chevron-right go" aria-hidden="true" />}</dt>
            <dd className={typeof value === 'string' && /^[ก-๙]/.test(value) ? 'words' : undefined}><span className="number">{shown}{unit && typeof value === 'number' && <small> {unit}</small>}</span>{note && <small className="note-line">{note}</small>}</dd>
          </div>
        )
      })}
    </dl>
  )
}

export interface Check extends Tile {
  to: string
  /** บอกว่าควรทำอะไรต่อ แสดงเฉพาะเมื่อต้องดู */
  hint: string
}

/** เรื่องที่ต้องดูขึ้นก่อนเป็นแถวใหญ่ เรื่องที่ไม่มีอะไรค้างย่อเหลือบรรทัดเดียวแต่ยังเปิดดูได้ */
export function Checklist({ items }: { items: Check[] }) {
  const due = items.filter((item) => item.alert)
  const calm = items.filter((item) => !item.alert)
  const amount = ({ value, unit }: Check) => (typeof value === 'number' ? `${value.toLocaleString('th-TH')} ${unit}` : value)
  return (
    <section className="panel checklist" data-aos="fade-up" aria-labelledby="checklist">
      <h2 id="checklist">ควรดูตอนนี้</h2>
      {due.length === 0 ? (
        <p className="all-clear"><i className="bi bi-check-circle-fill" aria-hidden="true" />ไม่มีเรื่องที่ต้องดูตอนนี้</p>
      ) : (
        <ul className="due">
          {due.map((item) => (
            <OpenRow as="li" key={item.to + item.label} to={item.to}>
              <i className={`bi ${item.icon}`} aria-hidden="true" />
              <div><Link to={item.to}>{item.label}</Link><small>{item.hint}</small></div>
              <b>{amount(item)}</b>
            </OpenRow>
          ))}
        </ul>
      )}
      {calm.length > 0 && (
        <ul className="calm">
          {calm.map((item) => <li key={item.label}><Link to={item.to}>{item.label}</Link> <b>{amount(item)}</b></li>)}
        </ul>
      )}
    </section>
  )
}
