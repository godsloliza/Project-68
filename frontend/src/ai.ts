import type { Language, Person, Student } from './api'

/** ค่าประมาณว่าโค้ดคล้ายที่ AI เขียนแค่ไหน ไม่ใช่สัดส่วนที่ AI เขียน ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น */
export type AiPolicy = 'forbidden' | 'declare' | 'allowed'
export type AiLevel = 'high' | 'some' | 'low'
export type AiGroup = AiLevel | 'unrated' | 'waiting' | 'traces'
export type AiReview = 'new' | 'cleared' | 'talk'

type Tone = 'warn' | 'wait' | 'plain'
export const AI_LEVELS: Record<AiLevel, { name: string; tone: Tone; icon: string }> = {
  high: { name: 'คล้ายมาก', tone: 'warn', icon: 'bi-search' },
  some: { name: 'คล้ายบางส่วน', tone: 'wait', icon: 'bi-circle-half' },
  low: { name: 'ไม่พบที่น่าสังเกต', tone: 'plain', icon: 'bi-dash-circle' },
}
export const AI_GROUPS: Record<AiGroup, string> = {
  high: AI_LEVELS.high.name, some: AI_LEVELS.some.name, low: AI_LEVELS.low.name, unrated: 'ประเมินไม่ได้', waiting: 'รอประเมิน', traces: 'พบข้อความจากการคุยกับ AI',
}
export const AI_REVIEWS: Record<AiReview, string> = { new: 'ยังไม่พิจารณา', cleared: 'ตรวจแล้วไม่พบปัญหา', talk: 'ควรคุยกับนักศึกษา' }

export const AI_POLICIES: Record<AiPolicy, { name: string; student: string; teacher: string }> = {
  forbidden: { name: 'ห้ามใช้ AI', student: 'งานนี้ห้ามใช้ AI ช่วยเขียนโค้ด', teacher: 'งานนี้ห้ามใช้ AI ให้ดูเหตุผลและคุยกับนักศึกษาก่อนสรุป' },
  declare: { name: 'ใช้ AI ได้ แต่ต้องแจ้ง', student: 'ใช้ AI ช่วยได้ แต่ต้องแจ้งอาจารย์ว่าใช้ส่วนไหน', teacher: 'งานนี้ใช้ AI ได้เมื่อแจ้ง ให้ดูว่านักศึกษาแจ้งไว้แล้วหรือไม่' },
  allowed: { name: 'ใช้ AI ได้', student: 'ใช้ AI ช่วยได้', teacher: 'งานนี้ใช้ AI ได้ ค่านี้จึงเป็นข้อมูลประกอบเท่านั้น ไม่ใช่ข้อสังเกต' },
}

const OUTCOMES: Record<string, string> = {
  short: 'โค้ดสั้นเกินไปที่จะประเมิน',
  language: 'ข้อมูลไม่พอที่จะประเมิน',
  unparsable: 'อ่านโค้ดได้ไม่ครบ จึงประเมินไม่ได้',
}
export const unrated = (outcome: string | null) => OUTCOMES[outcome ?? ''] ?? 'ข้อมูลไม่พอที่จะประเมิน'

export interface AiCounts { submitted: number; high: number; some: number; low: number; unrated: number; waiting: number; traces: number }
export interface AiSummary extends AiCounts {
  assignments: (AiCounts & { assignment_id: number; title: string; course_id: number; course_code: string; course_name: string })[]
}
/** จำนวนที่มีตัวเลขให้ดู */
export const rated = (counts: AiCounts) => counts.high + counts.some + counts.low

export interface AiReason { name: string; value: number; usual: number; toward: 'ai' | 'human' }
export interface AiCheck {
  submission_id: number
  status: 'queued' | 'running' | 'done' | 'failed'
  outcome: string | null
  percent: number | null
  level: AiLevel | null
  model_version: string
  reasons: AiReason[]
  traces: { file: number; line: number; text: string }[]
  /** จำนวนงานก่อนหน้าที่ใช้เทียบ */
  earlier: number
  changes: { name: string; value: number; low: number; high: number }[]
  review: AiReview
  note: string
  reviewer: Person | null
  reviewed_at: string | null
  finished_at: string | null
}
export interface AiRow {
  submission_id: number
  student: Student
  section_name: string | null
  assignment_id: number
  assignment_title: string
  course_code: string
  course_name: string
  policy: AiPolicy | null
  language: Language
  status: AiCheck['status']
  outcome: string | null
  percent: number | null
  level: AiLevel | null
  traces: number
  review: AiReview
}
export const aiWaiting = (item: { status: string }) => item.status === 'queued' || item.status === 'running'

// share แสดงเป็นร้อยละ
const FEATURES: Record<string, [text: string, share?: boolean]> = {
  line_mean: ['ความยาวเฉลี่ยของบรรทัด (ตัวอักษร)'], line_spread: ['ความต่างของความยาวแต่ละบรรทัด'],
  line_long: ['บรรทัดที่ยาวเกิน 79 ตัวอักษร', true], blank: ['บรรทัดว่าง', true],
  tab_indent: ['บรรทัดที่ย่อหน้าด้วยแท็บ', true], indent_four: ['บรรทัดที่ย่อหน้าครั้งละ 4 ช่อง', true],
  trailing_space: ['บรรทัดที่มีช่องว่างเกินท้ายบรรทัด', true], lone_brace: ['ปีกกาเปิดที่อยู่บรรทัดเดียวลำพัง', true],
  many_on_line: ['บรรทัดที่มีหลายคำสั่ง', true], operator_space: ['ตัวดำเนินการที่เว้นวรรคสองข้าง', true],
  comma_space: ['จุลภาคที่เว้นวรรคตามหลัง', true], name_length: ['ความยาวเฉลี่ยของชื่อตัวแปร (ตัวอักษร)'],
  name_single: ['ชื่อที่มีตัวอักษรเดียว', true], name_snake: ['ชื่อแบบ snake_case', true],
  name_camel: ['ชื่อแบบ camelCase', true], name_reuse: ['การใช้ชื่อเดิมซ้ำ'],
  tokens_per_line: ['จำนวนคำต่อบรรทัด'], depth_mean: ['ความลึกเฉลี่ยของโครงสร้าง'],
  functions: ['ฟังก์ชันต่อ 10 บรรทัด'], function_lines: ['ความยาวของฟังก์ชัน'], strings: ['ข้อความในโค้ดต่อ 10 คำ'],
}
const number = (value: number, share?: boolean) => (share ? `${Math.round(value * 100)}%` : value.toLocaleString('th-TH', { maximumFractionDigits: 1 }))

export const describeChange = ({ name, value, low, high }: AiCheck['changes'][number]) =>
  `${FEATURES[name]?.[0] ?? name} ${number(value, true)} จากเดิม ${low === high ? number(low, true) : `${number(low, true)} ถึง ${number(high, true)}`}`

export function explain({ name, value, usual }: AiReason): string {
  const [text, share] = FEATURES[name] ?? [name]
  return `${text} ${number(value, share)} ส่วนโค้ดที่คนเขียนในชุดตัวอย่างเฉลี่ย ${number(usual, share)}`
}
