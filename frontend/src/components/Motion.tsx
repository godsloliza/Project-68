import { LazyMotion, MotionConfig } from 'motion/react'
import * as m from 'motion/react-m'
import { useLayoutEffect, useState, type ReactNode } from 'react'
import { calm } from '../motion'

const load = () => import('../motionFeatures').then((module) => module.default)

/** ตัวเคลื่อนไหวโหลดแยกทีหลัง ระหว่างนั้นหรือถ้าโหลดไม่ได้ ทุกอย่างแสดงตามปกติโดยไม่ขยับ */
export function MotionRoot({ children }: { children: ReactNode }) {
  return (
    <LazyMotion features={load} strict>
      <MotionConfig reducedMotion="user" transition={{ duration: 0.25, ease: [0.2, 0.7, 0.2, 1] }}>{children}</MotionConfig>
    </LazyMotion>
  )
}

/** เส้นใต้แท็บที่เลื่อนไปหาแท็บที่เลือก group ต้องไม่ซ้ำกันในหน้าเดียว */
export const TabLine = ({ group, active }: { group: string; active: string }) => (
  <m.i className="tab-line" layoutId={`tabs-${group}`} layoutDependency={active} aria-hidden="true" />
)

const COUNT_MS = 400

/** ตัวเลขนับขึ้นครั้งเดียวตอนเปิดหน้า ค่าที่เปลี่ยนภายหลังแสดงทันที */
export function Count({ value, format = (n) => Math.round(n).toLocaleString('th-TH') }: { value: number; format?: (value: number) => string }) {
  const [part, setPart] = useState(1)
  useLayoutEffect(() => {
    if (calm()) return
    let frame = 0
    let start = 0
    const step = (time: number) => {
      start ||= time
      const done = Math.min((time - start) / COUNT_MS, 1)
      setPart(1 - (1 - done) ** 3)
      if (done < 1) frame = requestAnimationFrame(step)
    }
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPart(0)
    frame = requestAnimationFrame(step)
    return () => {
      cancelAnimationFrame(frame)
      setPart(1)
    }
  }, [])
  const final = format(value)
  return <span className="count" style={{ minWidth: `${final.length}ch` }}>{part === 1 ? final : format(value * part)}</span>
}
