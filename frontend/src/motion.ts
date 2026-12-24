import AOS from 'aos'

export const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * เริ่ม AOS ครั้งเดียวก่อนวาดหน้าแรก
 * CSS ซ่อนส่วนที่ติด data-aos เฉพาะเมื่อมี class aos-ready ถ้าโหลดหรือเริ่มไม่ได้ เนื้อหาจึงยังเห็นครบ
 */
export function startScrollEffects() {
  if (calm()) return
  try {
    AOS.init({ once: true, duration: 400, easing: 'ease-out-cubic', offset: 24 })
    document.documentElement.classList.add('aos-ready')
  } catch {
    // ไม่มีการเคลื่อนไหวก็ใช้งานได้ครบ
  }
}

/** ความสูงของหน้าเปลี่ยนเมื่อข้อมูลมาถึงหรือเปลี่ยนหน้า จุดเริ่มของ AOS ต้องคำนวณใหม่ */
export function watchHeight(element: HTMLElement) {
  let timer = 0
  const observer = new ResizeObserver(() => {
    window.clearTimeout(timer)
    timer = window.setTimeout(() => document.documentElement.classList.contains('aos-ready') && AOS.refresh(), 80)
  })
  observer.observe(element)
  return () => {
    window.clearTimeout(timer)
    observer.disconnect()
  }
}

/** แสงตามเมาส์บนการ์ดและแถว ใช้ตัวฟังตัวเดียวทั้งหน้า และไม่ทำงานกับจอสัมผัส */
export function startPointerGlow() {
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
  let frame = 0
  document.addEventListener('pointermove', (event) => {
    if (frame) return
    frame = requestAnimationFrame(() => {
      frame = 0
      const card = (event.target as Element | null)?.closest?.<HTMLElement>('.panel, .tile, .case, .ledger > li, .console, .login-intro')
      if (!card) return
      const box = card.getBoundingClientRect()
      card.style.setProperty('--mx', `${event.clientX - box.left}px`)
      card.style.setProperty('--my', `${event.clientY - box.top}px`)
    })
  }, { passive: true })
}

const cheered = new Set<number>()

/** ฉลองครั้งเดียวต่อการส่ง เมื่อผ่านทุกชุดขณะที่นักศึกษารอดูอยู่ */
export function celebrate(submission: number) {
  if (calm() || cheered.has(submission)) return
  cheered.add(submission)
  void import('canvas-confetti').then(({ default: confetti }) => {
    const base = { colors: ['#17594a', '#4fa58c', '#f2b65a', '#ffffff'], disableForReducedMotion: true, ticks: 160, startVelocity: 42 }
    void confetti({ ...base, particleCount: 70, angle: 60, spread: 60, origin: { x: 0, y: 0.75 } })
    void confetti({ ...base, particleCount: 70, angle: 120, spread: 60, origin: { x: 1, y: 0.75 } })
  }, () => {})
}
