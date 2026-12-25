import type { ReactNode } from 'react'

export interface Applied {
  /** บอกครบในตัว เช่น "วิชา CS101" */
  label: string
  clear: () => void
}

interface Props {
  children: ReactNode
  /** ตัวกรองที่ใช้อยู่ ค่าว่างถูกข้าม */
  applied?: (Applied | false | '' | null | undefined)[]
  onClear?: () => void
}

/** ช่องค้นหาและตัวกรองของรายการ บอกเสมอว่ากำลังกรองด้วยอะไรและเอาออกได้ทีละตัว */
export function FilterBar({ children, applied = [], onClear }: Props) {
  const active = applied.filter((item): item is Applied => !!item)
  return (
    <div className="filter-bar" role="search">
      <div className="filter">{children}</div>
      {active.length > 0 && (
        <div className="applied">
          <span>กรองอยู่</span>
          {active.map((item) => (
            <button key={item.label} type="button" onClick={item.clear}>
              {item.label}<i className="bi bi-x-lg" aria-hidden="true" /><span className="visually-hidden"> เอาตัวกรองนี้ออก</span>
            </button>
          ))}
          {onClear && <button type="button" className="clear" onClick={onClear}>ล้างตัวกรองทั้งหมด</button>}
        </div>
      )}
    </div>
  )
}
