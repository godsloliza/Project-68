import { useEffect, useState, type ReactNode } from 'react'
import type { Page } from '../api'
import { useApi } from '../useApi'
import { EmptyState, ErrorState, Loading } from './States'

const LIMIT = 20

interface Props<T> {
  /** ใส่ key เป็น path เดียวกัน เพื่อกลับไปหน้าแรกเมื่อเปลี่ยนตัวกรอง */
  path: string
  icon: string
  empty: ReactNode
  /** เพิ่มค่าเมื่อแก้ข้อมูลแล้ว เพื่อโหลดรายการใหม่ */
  version?: number
  children: (items: T[]) => ReactNode
}

export function PagedList<T>({ path, icon, empty, version = 0, children }: Props<T>) {
  const [offset, setOffset] = useState(0)
  const separator = path.includes('?') ? '&' : '?'
  const { data, error, retry, reload } = useApi<Page<T>>(
    `${path}${separator}limit=${LIMIT}&offset=${offset}`,
  )
  useEffect(() => {
    if (version) reload()
  }, [version, reload])

  // รายการสุดท้ายของหน้าถูกลบไปแล้ว
  if (data && data.items.length === 0 && offset > 0) setOffset(Math.max(0, offset - LIMIT))

  if (error) return <ErrorState message={error} onRetry={retry} />
  if (!data) return <Loading />
  if (data.items.length === 0) return <EmptyState icon={icon}>{empty}</EmptyState>
  return (
    <>
      {children(data.items)}
      {data.total > LIMIT && (
        <nav className="pager" aria-label="เปลี่ยนหน้า">
          <span>
            {offset + 1}-{offset + data.items.length} จาก {data.total.toLocaleString('th-TH')}
          </span>
          <button type="button" className="btn btn-outline-primary btn-sm" disabled={offset === 0} onClick={() => setOffset(offset - LIMIT)}>
            ก่อนหน้า
          </button>
          <button type="button" className="btn btn-outline-primary btn-sm" disabled={offset + LIMIT >= data.total} onClick={() => setOffset(offset + LIMIT)}>
            ถัดไป
          </button>
        </nav>
      )}
    </>
  )
}
