import type { Language, Person, Student } from './api'

/** ความคล้ายเป็นข้อมูลให้ผู้สอนพิจารณา ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น */
export type Review = 'new' | 'cleared' | 'suspected'

export interface Run {
  id: number
  assignment_id: number
  language: Language
  status: 'queued' | 'running' | 'done' | 'failed'
  error: string | null
  automatic: boolean
  created_by: Person | null
  created_at: string
  finished_at: string | null
  submissions: number
  outdated: boolean
}

export interface Overview {
  can_edit: boolean
  languages: { language: Language; submissions: number; base_files: { id: number; path: string; size: number }[] }[]
  runs: Run[]
}

/** student และ submission_id ว่างเมื่ออยู่นอกกลุ่มที่สอน */
export interface Member {
  submission_id: number | null
  student: Student | null
  section_name: string | null
}

export type MemberState = 'ok' | 'partial' | 'short' | 'unparsable' | 'too_large'

export interface RunDetail extends Run {
  assignment_title: string
  course_code: string
  tool_version: string
  min_tokens: number
  short_tokens: number
  has_base_code: boolean
  /** ว่างเมื่อผลนี้ไม่ได้เทียบโครงสร้าง เช่นผลที่วิเคราะห์ก่อนมีวิธีนี้ */
  structure_version: string
  min_nodes: number
  problems: (Member & { state: MemberState; structure: MemberState | null })[]
  clusters: { average: number; members: Member[] }[]
  distribution: number[]
  groups: { similar: number; identical: number; short: number }
  sections: string[]
}

export interface Pair {
  id: number
  first: Member
  second: Member
  average: number | null
  maximum: number | null
  /** ร้อยละของโครงสร้าง (AST) ที่ตรงกัน */
  structure: number | null
  structure_partial: boolean
  is_identical: boolean
  is_short: boolean
  is_partial: boolean
  review: Review
}

export interface Side extends Member {
  attempt: number
  submitted_at: string
  files: { id: number; path: string; content: string }[]
}

export interface Match {
  first_file: number
  first_start: number
  first_end: number
  second_file: number
  second_start: number
  second_end: number
  tokens: number
}

export interface PairDetail extends Pair {
  run: Run
  assignment_title: string
  first: Side
  second: Side
  matches: Match[]
  note: string
  reviewed_by: Person | null
  reviewed_at: string | null
}

export const active = (run: Run) => run.status === 'queued' || run.status === 'running'

export const nameOf = (member: Member) => member.student?.full_name ?? 'นักศึกษากลุ่มอื่น'

const percent = (value: number) => `${Math.round(value)}%`

/** ค่าที่ได้จากไฟล์ที่อ่านไม่ครบอาจต่ำกว่าจริง จึงไม่แสดง 0% */
export function similar(pair: Pair, key: 'average' | 'maximum'): string {
  const value = pair[key]
  if (value === null) return 'เทียบไม่ได้'
  return pair.is_partial && value < 1 ? 'ตรวจได้ไม่ครบ' : percent(value)
}

export function structure(pair: Pair): string {
  if (pair.structure === null) return 'ไม่มีผล'
  return pair.structure_partial && pair.structure < 1 ? 'ตรวจได้ไม่ครบ' : percent(pair.structure)
}

export const RUN_ERRORS: Record<string, string> = {
  base_code: 'อ่านโค้ดตั้งต้นไม่ได้ หรือโค้ดตั้งต้นสั้นเกินไป แก้หรือลบโค้ดตั้งต้นแล้ววิเคราะห์ใหม่',
  timeout: 'ใช้เวลานานเกินกำหนด ลองวิเคราะห์ใหม่ ถ้ายังไม่สำเร็จอาจมีไฟล์ที่ใหญ่หรือซับซ้อนผิดปกติ',
  system: 'ระบบขัดข้อง ลองวิเคราะห์ใหม่อีกครั้ง',
}

export interface Block {
  /** เลขที่แสดง เริ่มจาก 1 */
  id: number
  start: number
  end: number
}

/** บรรทัดของอีกฝั่งที่ตรงกับบรรทัดนี้ ใช้ตอนเลื่อนพร้อมกัน */
export function partnerLine(line: number, from: Block[], to: Block[]): number {
  const before = from.filter((block) => block.start <= line && to.some((other) => other.id === block.id))
  if (before.length === 0) return line
  const near = before.reduce((best, block) => (block.start > best.start ? block : best))
  const other = to.find((block) => block.id === near.id)!
  if (line > near.end) return other.end + line - near.end
  return other.start + Math.round(((line - near.start) / Math.max(near.end - near.start, 1)) * (other.end - other.start))
}
