import type { Language } from './api'

/** ภาษาที่มีตัวตรวจแล้ว ตรงกับ SUPPORTED ใน backend/app/services/judging.py */
const CHECKED: Language[] = ['python', 'c', 'cpp']
export const hasChecker = (language: Language) => CHECKED.includes(language)

/** ยังรอผล และจะมีผลตามมา */
export const isPending = (item: { status: string | null; language: Language | null }) =>
  item.status === 'queued' && item.language !== null && hasChecker(item.language)

export const points = (score: number) => score.toLocaleString('th-TH', { maximumFractionDigits: 2 })
