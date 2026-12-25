import type { Language, Person, Student } from './api'

/** ความคล้ายเป็นข้อมูลให้ผู้สอนพิจารณา ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น */
export type Review = 'new' | 'cleared' | 'suspected'

/** ระดับช่วยจัดลำดับว่าควรเปิดดูคู่ใดก่อน ไม่ใช่คำตัดสินว่าลอก */
export type Level = 'check' | 'some' | 'basic' | 'none'
export const LEVELS: Record<Level, { name: string; tone: 'warn' | 'wait' | 'plain'; icon: string; help: string }> = {
  check: { name: 'ควรตรวจสอบ', tone: 'warn', icon: 'bi-search', help: 'เหมือนกันมากกว่าที่คนส่วนใหญ่ในห้องเขียน' },
  some: { name: 'พบบางส่วน', tone: 'wait', icon: 'bi-circle-half', help: 'เหมือนกันบางส่วน ดูเมื่อมีเวลา' },
  basic: { name: 'น่าจะเป็นพื้นฐานร่วม', tone: 'plain', icon: 'bi-people', help: 'คล้ายกันเพราะโจทย์สั้นหรือทั้งห้องเขียนแบบเดียวกัน' },
  none: { name: 'ไม่พบที่น่าสังเกต', tone: 'plain', icon: 'bi-dash-circle', help: 'ความคล้ายอยู่ในระดับที่พบได้ทั่วไป' },
}
export const NOTHING_FOUND = 'ไม่พบ Code ที่มีความคล้ายคลึงในขณะนี้ (0 รายการ)'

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
  /** จำนวนคู่ที่ควรดู มีเฉพาะผลที่เสร็จแล้ว */
  notable: number | null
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
  /** ผลที่วิเคราะห์ก่อนมีระดับเป็น false */
  has_levels: boolean
  levels: Record<Level, number>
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
  level: Level | null
  review: Review
}

/** unrated คือผลที่วิเคราะห์ก่อนมีการจัดระดับ */
export type FoundLevel = Level | 'unrated'
export const NOTABLE: FoundLevel[] = ['check', 'some', 'unrated']

export interface FoundPair extends Pair {
  language: Language
  assignment_id: number
  assignment_title: string
  course_code: string
  course_name: string
  signals: Signals | null
}

export interface FoundSummary {
  runs: number
  high_percent: number
  assignments: { assignment_id: number; title: string; course_id: number; course_code: string; course_name: string; levels: Record<FoundLevel, number> }[]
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

export interface Signals {
  statements: number
  statements_all: number
  shared: number
  flow: number
  adjusted: number | null
  functions: { first: string; first_line: number; second: string; second_line: number; percent: number }[]
  names: string[]
  comments: string[]
  shown: 'token' | 'structure' | 'statements'
}

export interface PairDetail extends Pair {
  signals: Signals | null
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

/** เหตุผลของระดับเป็นประโยคที่ผู้สอนตรวจตามได้ */
export function reasons(pair: Pair & { signals: Signals | null }): string[] {
  const { signals: found, structure: tree } = pair
  const out: string[] = []
  if (pair.is_identical) out.push('ไฟล์เหมือนกันทุกตัวอักษร')
  if (pair.is_short) out.push('โค้ดสั้นมาก ความเหมือนอาจเกิดจากโจทย์ที่เขียนได้แบบเดียว')
  if (found) {
    if (found.shared > 0 && found.statements >= 40) out.push(`มีคำสั่งเหมือนกัน ${found.shared} คำสั่งเมื่อไม่ดูชื่อตัวแปร คิดเป็น ${percent(found.statements)} ของฝั่งที่สั้นกว่า`)
    if (found.functions.length > 0) out.push(`มีฟังก์ชันที่เนื้อในเหมือนกัน ${found.functions.length} คู่`)
    if (found.names.length > 0) out.push(`ใช้ชื่อเฉพาะตรงกัน ${found.names.length} ชื่อที่คนอื่นแทบไม่ใช้`)
    if (found.comments.length > 0) out.push(`มีคอมเมนต์เหมือนกันทุกตัวอักษร ${found.comments.length} แห่ง`)
    if (tree !== null && found.adjusted !== null && tree - found.adjusted >= 15) out.push(`โครงสร้างตรงกัน ${percent(tree)} แต่เหลือ ${percent(found.adjusted)} เมื่อไม่นับส่วนที่คนส่วนใหญ่ในห้องเขียนเหมือนกัน`)
  }
  if (pair.is_partial || pair.structure_partial) out.push('อ่านโค้ดได้ไม่ครบ ค่าจริงอาจสูงกว่านี้')
  if (out.length === 0) out.push(pair.level ? LEVELS[pair.level].help : 'วิเคราะห์ไว้ก่อนมีการจัดระดับ จึงยังไม่มีเหตุผล')
  return out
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
