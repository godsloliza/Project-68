import type { MouseEvent, ReactNode } from 'react'
import { useNavigate } from 'react-router'

const CONTROLS = 'a, button, input, select, textarea, label, summary, [role="menu"], .menu-list'

interface Props {
  /** ไม่ใส่เมื่อแถวนี้ไม่มีอะไรให้เปิด แถวจะไม่ตอบสนองเมาส์ */
  to?: string
  as?: 'tr' | 'li'
  children: ReactNode
}

/**
 * แถวที่กดตรงไหนก็เปิดได้ ในแถวต้องมีลิงก์จริงไปที่เดียวกันเสมอ
 * คีย์บอร์ดและโปรแกรมอ่านจอใช้ลิงก์นั้น ส่วนการกดที่แถวเป็นทางลัดของเมาส์และนิ้ว
 */
export function OpenRow({ to, as: Row = 'tr', children }: Props) {
  const navigate = useNavigate()
  if (!to) return <Row>{children}</Row>

  const own = (event: MouseEvent) => event.defaultPrevented || !!(event.target as Element).closest(CONTROLS)
  return (
    <Row
      className="open-row"
      onClick={(event) => {
        if (own(event) || window.getSelection()?.toString()) return // กำลังเลือกข้อความเพื่อคัดลอก
        if (event.ctrlKey || event.metaKey || event.shiftKey) window.open(to, '_blank', 'noopener')
        else navigate(to)
      }}
      onMouseDown={(event) => {
        if (event.button === 1 && !own(event)) event.preventDefault() // ไม่ให้เข้าโหมดเลื่อนอัตโนมัติ
      }}
      onAuxClick={(event) => {
        if (event.button === 1 && !own(event)) window.open(to, '_blank', 'noopener')
      }}
    >
      {children}
    </Row>
  )
}
