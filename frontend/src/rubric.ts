import type { Language, Student } from './api'
import { points } from './judging'

export type Component = 'tests' | 'compile' | 'structure' | 'quality'
export type ElementKind = 'function' | 'class' | 'loop' | 'nested_loop' | 'condition' | 'recursion' | 'call' | 'no_call'

export interface RubricElement {
  kind: ElementKind
  name: string
  deduct: number
  hidden: boolean
}

export interface Rubric {
  weights: Record<Component, number>
  failed_cap: number
  elements: RubricElement[]
}

/** ที่ทุกคนที่เห็นงานเห็นได้ */
export type RubricSummary = Rubric & { hidden_elements: number }

export interface Reference {
  language: Language
  solution: number
  files: { id: number; path: string; size: number }[]
}

export interface RubricData {
  rubric: Rubric | null
  version: number
  can_edit: boolean
  references: Reference[]
  missing_references: Language[]
}

export interface Breakdown {
  rubric_version: number
  max_score: number
  /** percent ว่างเมื่อด้านนั้นตรวจไม่ได้ และน้ำหนักถูกเฉลี่ยไปด้านอื่น */
  components: { key: Component; weight: number; max: number; earned: number; percent: number | null }[]
  deductions: { kind: 'cap' | 'element' | 'late'; percent: number; points: number; element?: number }[]
  before: number
  total: number
  progress: number
  elements: { kind: ElementKind | null; name: string; deduct: number; hidden: boolean; found: boolean | null }[]
  compiled: boolean
  complete: boolean
  tests: [number, number]
  reference: number | null
  unused: string[]
  issues: number | null
}

export interface Example {
  name: 'perfect' | 'half' | 'broken' | 'empty' | 'late'
  score: number
  breakdown: Breakdown
}

export interface Preview {
  status: 'queued' | 'running' | 'done' | 'failed'
  rubric: Rubric
  created_at: string
  rows: { submission_id: number; student: Student; attempt: number; before: number | null; after: number; is_overridden: boolean; breakdown: Breakdown }[]
}

/** ค่าแนะนำ ตรงกับค่าเริ่มต้นใน backend/app/schemas/rubric.py */
export const DEFAULT_RUBRIC: Rubric = { weights: { tests: 70, compile: 10, structure: 20, quality: 0 }, failed_cap: 30, elements: [] }

export const COMPONENTS: Record<Component, { name: string; help: string; icon: string }> = {
  tests: { name: 'ผลการทำงานของโปรแกรม', help: 'สัดส่วน test case ที่ผ่าน ตามน้ำหนักของแต่ละชุด', icon: 'bi-play-circle' },
  compile: { name: 'ความถูกต้องของโค้ด', help: 'คอมไพล์ผ่าน และทำโจทย์ไปแล้วอย่างน้อยครึ่งหนึ่งจึงได้เต็ม', icon: 'bi-check2-square' },
  structure: { name: 'โครงสร้างและแนวทาง', help: 'มีส่วนที่กำหนด และโครงสร้างใกล้เคียงเฉลย ถ้าผ่านทุกชุดได้เต็มเสมอ', icon: 'bi-diagram-3' },
  quality: { name: 'คุณภาพของโค้ด', help: 'เริ่มจากเต็ม แล้วลด 10% ต่อคำแนะนำหนึ่งข้อ', icon: 'bi-stars' },
}
export const COMPONENT_KEYS = Object.keys(COMPONENTS) as Component[]

export const ELEMENTS: Record<ElementKind, { name: string; needs?: 'required' | 'optional' }> = {
  function: { name: 'ฟังก์ชันหรือเมธอดชื่อ', needs: 'required' },
  class: { name: 'คลาส', needs: 'optional' },
  loop: { name: 'ลูป' },
  nested_loop: { name: 'ลูปซ้อน' },
  condition: { name: 'เงื่อนไข' },
  recursion: { name: 'ฟังก์ชันที่เรียกตัวเอง', needs: 'optional' },
  call: { name: 'เรียกใช้', needs: 'required' },
  no_call: { name: 'ห้ามเรียกใช้', needs: 'required' },
}

export const elementName = (item: { kind: ElementKind | null; name: string }) =>
  item.kind === null ? 'ข้อกำหนดที่ไม่เปิดเผย' : `${ELEMENTS[item.kind].name}${item.name ? ` ${item.name}` : ''}`

export function deductionReason(item: Breakdown['deductions'][number], breakdown: Breakdown): string {
  if (item.kind === 'cap') return `คอมไพล์ไม่ผ่าน คะแนนรวมจึงไม่เกิน ${item.percent}% ของคะแนนเต็ม`
  if (item.kind === 'late') return `ส่งช้า หัก ${item.percent}% ของคะแนนที่เหลือ`
  const element = breakdown.elements[item.element!]
  return element.kind === 'no_call' ? `ใช้ ${element.name} ซึ่งโจทย์ห้ามใช้` : `ขาด${elementName(element)}`
}

/** อธิบายว่าคะแนนของด้านหนึ่งมาจากอะไร */
export function componentReason(key: Component, breakdown: Breakdown): string {
  const { compiled, complete, tests, elements, reference, issues } = breakdown
  const part = breakdown.components.find((item) => item.key === key)
  if (part?.percent === null) return 'ตรวจด้านนี้ไม่ได้ น้ำหนักจึงเฉลี่ยไปด้านอื่น'
  if (key === 'tests') return compiled ? `ผ่าน ${tests[0]} จาก ${tests[1]} ชุด` : 'คอมไพล์ไม่ผ่าน จึงยังไม่ได้รัน'
  if (key === 'compile') return !compiled ? 'คอมไพล์ไม่ผ่าน' : part!.percent === 100 ? 'คอมไพล์ผ่าน' : 'คอมไพล์ผ่าน แต่ยังทำโจทย์ได้ไม่ถึงครึ่ง'
  if (key === 'quality') return !compiled ? 'ตรวจเมื่อคอมไพล์ผ่าน' : issues ? `มีคำแนะนำ ${issues} ข้อ` : 'ไม่มีคำแนะนำ'
  if (complete) return 'ผ่านทุกชุดแล้ว จึงได้เต็มไม่ว่าใช้วิธีใด'
  const wanted = elements.filter((item) => item.kind !== null && item.kind !== 'no_call')
  const parts = []
  if (wanted.length) parts.push(`มีส่วนที่กำหนด ${wanted.filter((item) => item.found).length} จาก ${wanted.length} ข้อ`)
  if (reference !== null) parts.push(`โครงสร้างตรงกับแนวทางเฉลย ${points(reference)}%`)
  return parts.join(' และ ')
}

export const weightSum = (rubric: Rubric) => COMPONENT_KEYS.reduce((sum, key) => sum + rubric.weights[key], 0)

/** ตรวจให้รู้ผลทันทีระหว่างแก้ เซิร์ฟเวอร์ตรวจซ้ำทั้งหมด */
export function rubricProblem(rubric: Rubric): string | null {
  const { weights, failed_cap: cap, elements } = rubric
  const whole = (value: number) => Number.isInteger(value) && value >= 0 && value <= 100
  if (![...Object.values(weights), cap, ...elements.map((item) => item.deduct)].every(whole)) return 'น้ำหนักและร้อยละต้องเป็นจำนวนเต็ม 0 ถึง 100'
  if (weightSum(rubric) !== 100) return `น้ำหนักรวมต้องเป็น 100 ตอนนี้ได้ ${weightSum(rubric)}`
  if (!weights.tests && !weights.structure) return 'ผลการทำงานหรือโครงสร้างต้องมีน้ำหนักอย่างน้อยหนึ่งด้าน'
  for (const item of elements) {
    if (ELEMENTS[item.kind].needs === 'required' && !item.name) return `กรอกชื่อของข้อกำหนด "${ELEMENTS[item.kind].name}"`
    if (item.name && !/^[\p{L}_][\p{L}\p{N}\p{M}_]*(\.[\p{L}_][\p{L}\p{N}\p{M}_]*)*$/u.test(item.name)) return `ชื่อ ${item.name} ไม่ใช่ชื่อที่ใช้ในโค้ดได้`
    if (item.kind === 'no_call' && !item.deduct) return `กำหนดว่าหักเท่าไรเมื่อใช้ ${item.name}`
  }
  return new Set(elements.map((item) => `${item.kind} ${item.name}`)).size === elements.length ? null : 'มีข้อกำหนดซ้ำกัน'
}
