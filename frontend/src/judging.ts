import type { Language } from './api'

/** ยังรอผลตรวจ */
export const isPending = (item: { status: string | null }) => item.status === 'queued'

export const points = (score: number) => score.toLocaleString('th-TH', { maximumFractionDigits: 2 })

/** ตัวรันของสองภาษานี้ใช้หน่วยความจำและเวลาเริ่มของตัวเอง ตรงกับ RUNTIME_MEMORY_MB ใน backend/worker/judge.py */
export const RUNTIME_MEMORY_MB = 512
export const RUNTIME_SECONDS = 2
export const needsRuntime = (languages: Language[]) => languages.some((item) => item === 'java' || item === 'csharp')

export function limits({ time_limit_ms: time, memory_limit_mb: memory, allowed_languages: languages }: { time_limit_ms: number; memory_limit_mb: number; allowed_languages: Language[] }): string {
  const more = needsRuntime(languages) && memory < RUNTIME_MEMORY_MB ? ` (Java และ C# ${RUNTIME_MEMORY_MB} MB)` : ''
  return `${time / 1000} วินาที, ${memory} MB${more}`
}
