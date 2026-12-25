import type { CSSProperties, ReactNode } from 'react'
import { Link } from 'react-router'
import { Count } from './Motion'
import { Crumbs } from './PageHeader'

const LINES = Array.from({ length: 40 }, (_, line) => line + 1).join('\n')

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
      <pre className="console-lines" aria-hidden="true">{LINES}</pre>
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

/** แถวเดียวใต้การ์ด สำหรับสถานะที่ปกติเป็นศูนย์ */
export function StatusRow({ title, items }: { title: string; items: Tile[] }) {
  return (
    <section className="status-row" aria-label={title}>
      <h2>{title}</h2>
      <ul className="plain">
        {items.map(({ label, value, unit, icon, to, alert }) => (
          <li key={label} className={alert && value ? 'alert-item' : undefined}><i className={`bi ${icon}`} aria-hidden="true" /><Link to={to!}>{label}</Link> <b>{value.toLocaleString('th-TH')} {unit}</b></li>
        ))}
      </ul>
    </section>
  )
}

/** แท่งต่อหนึ่งงาน ความสูงคือสัดส่วนคนที่ส่งแล้ว ตัวเลขจริงกำกับทุกแท่ง */
export function Turnout({ items }: { items: { id: number; title: string; done: number; total: number }[] }) {
  return (
    <figure className="turnout">
      <figcaption>คนที่ส่งแล้วในแต่ละงาน</figcaption>
      <ul>
        {items.map((item, index) => (
          <li key={item.id}>
            <b>{item.done}/{item.total}</b>
            <span className="column" aria-hidden="true"><i style={{ '--v': item.total ? item.done / item.total : 0, '--i': index } as CSSProperties} /></span>
            <span className="name" title={item.title}>{item.title}</span>
          </li>
        ))}
      </ul>
    </figure>
  )
}
