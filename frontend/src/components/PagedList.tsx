import { useEffect, useState, type ReactNode } from 'react'
import type { Page } from '../api'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'
import { ErrorState, Loading } from './States'

const LIMIT = 20
const FEW = 3

interface Props<T> {
  /** ใส่ key เป็น path เดียวกัน เพื่อกลับไปหน้าแรกเมื่อเปลี่ยนตัวกรอง */
  path: string
  /** แสดงเมื่อไม่มีรายการ ปกติใช้ EmptyState */
  empty: ReactNode
  /** เพิ่มค่าเมื่อแก้ข้อมูลแล้ว เพื่อโหลดรายการใหม่ */
  version?: number
  /** โหลดซ้ำเป็นระยะเมื่อมีรายการที่ยังรอผล */
  pending?: (item: T) => boolean
  /** บอกจำนวนทั้งหมดเหนือรายการ เช่น "คู่" */
  unit?: string
  /** ต่อท้ายเมื่อทั้งรายการมีไม่เกิน 3 รายการ หน้าจึงไม่ดูว่างเปล่า */
  few?: ReactNode
  children: (items: T[]) => ReactNode
}

export function PagedList<T>({ path, empty, version = 0, pending, unit, few, children }: Props<T>) {
  const [offset, setOffset] = useState(0)
  const separator = path.includes('?') ? '&' : '?'
  const { data, error, status, retry, reload } = useApi<Page<T>>(
    `${path}${separator}limit=${LIMIT}&offset=${offset}`,
  )
  useEffect(() => {
    if (version) reload()
  }, [version, reload])
  usePoll(!!pending && !!data?.items.some(pending), reload)

  // รายการสุดท้ายของหน้าถูกลบไปแล้ว
  if (data && data.items.length === 0 && offset > 0) setOffset(Math.max(0, offset - LIMIT))

  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading />
  if (data.items.length === 0) return empty
  return (
    <>
      {unit && <p className="list-total" role="status">ทั้งหมด {data.total.toLocaleString('th-TH')} {unit}</p>}
      <div data-aos="fade-up">{children(data.items)}</div>
      {data.total <= FEW && few}
      {data.total > LIMIT && (
        <nav className="pager" aria-label="เปลี่ยนหน้า">
          <span>
            {offset + 1}-{offset + data.items.length} จาก {data.total.toLocaleString('th-TH')}
          </span>
          <button type="button" className="btn btn-quiet btn-sm" disabled={offset === 0} onClick={() => setOffset(offset - LIMIT)}>
            ก่อนหน้า
          </button>
          <button type="button" className="btn btn-quiet btn-sm" disabled={offset + LIMIT >= data.total} onClick={() => setOffset(offset + LIMIT)}>
            ถัดไป
          </button>
        </nav>
      )}
    </>
  )
}
