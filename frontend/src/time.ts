/** ทั้งระบบแสดงและรับเวลาเป็นเวลาไทย ไม่ว่าเครื่องผู้ใช้จะตั้งเขตเวลาใด ส่วน API ใช้ UTC */
const ZONE = 'Asia/Bangkok'
const format = (options: Intl.DateTimeFormatOptions) => {
  const formatter = new Intl.DateTimeFormat('th-TH', { timeZone: ZONE, ...options })
  return (iso: string) => formatter.format(new Date(iso))
}

export const dateTime = format({ dateStyle: 'medium', timeStyle: 'short' })
export const dateTimeSeconds = format({ dateStyle: 'medium', timeStyle: 'medium' })
export const dayMonth = format({ day: 'numeric', month: 'short' })
export const clock = format({ timeStyle: 'short' })

/** แปลงเป็นค่าของช่อง datetime-local */
export function toInput(iso: string | null): string {
  if (!iso) return ''
  return new Date(iso).toLocaleString('sv-SE', { timeZone: ZONE }).slice(0, 16).replace(' ', 'T')
}

export const nowInput = () => toInput(new Date().toISOString())

export const fromInput = (value: string): string | null => (value ? `${value}:00+07:00` : null)

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR
export const SOON = DAY

export function timeLeft(iso: string, now: number): string {
  const left = new Date(iso).getTime() - now
  if (left <= 0) return 'เลยกำหนดแล้ว'
  if (left < MINUTE) return 'เหลือไม่ถึง 1 นาที'
  if (left < HOUR) return `เหลือ ${Math.floor(left / MINUTE)} นาที`
  if (left < DAY) return `เหลือ ${Math.floor(left / HOUR)} ชม. ${Math.floor((left % HOUR) / MINUTE)} นาที`
  return `เหลือ ${Math.floor(left / DAY)} วัน ${Math.floor((left % DAY) / HOUR)} ชม.`
}
