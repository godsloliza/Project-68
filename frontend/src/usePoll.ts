import { useEffect } from 'react'

const FIRST = 1000
const LONGEST = 8000

/** โหลดซ้ำเป็นระยะระหว่างที่ยังตรวจไม่เสร็จ ค่อย ๆ ถามห่างขึ้น และหยุดเมื่อแท็บถูกซ่อน */
export function usePoll(active: boolean, reload: () => void) {
  useEffect(() => {
    if (!active) return
    let delay = FIRST
    let timer = 0
    const next = () => {
      timer = window.setTimeout(() => {
        reload()
        delay = Math.min(delay * 1.3, LONGEST)
        next()
      }, delay)
    }
    const onVisible = () => {
      window.clearTimeout(timer)
      if (document.hidden) return
      delay = FIRST
      reload()
      next()
    }
    if (!document.hidden) next()
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [active, reload])
}
