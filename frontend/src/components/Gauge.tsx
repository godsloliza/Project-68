import type { CSSProperties, ReactNode } from 'react'

const TICKS = 48
const SWEEP = 270

/** หน้าปัดขีด ขีดติดไล่กันครั้งเดียวตอนเปิดหน้า ตัวเลขอยู่ตรงกลางเสมอ จึงไม่ต้องอ่านค่าจากขีด */
export function Gauge({ part, children }: { part: number; children: ReactNode }) {
  // ได้บ้างต้องติดอย่างน้อยหนึ่งขีด และยังไม่เต็มต้องไม่ติดครบ
  const lit = part <= 0 ? 0 : part >= 1 ? TICKS : Math.min(Math.max(Math.round(part * TICKS), 1), TICKS - 1)
  return (
    <div className="gauge">
      <svg viewBox="0 0 120 120" aria-hidden="true">
        {Array.from({ length: TICKS }, (_, tick) => (
          <line
            key={tick}
            x1="60" y1="5" x2="60" y2="14"
            className={tick < lit ? 'lit' : undefined}
            style={{ '--i': tick } as CSSProperties}
            transform={`rotate(${(tick * SWEEP) / (TICKS - 1) - SWEEP / 2} 60 60)`}
          />
        ))}
      </svg>
      <div>{children}</div>
    </div>
  )
}
