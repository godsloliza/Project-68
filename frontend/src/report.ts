import type { Language, Page, RosterRow, Student } from './api'
import type { Component } from './rubric'
import type { Level, Member, Review } from './similarity'

export type State = 'on_time' | 'late' | 'missing' | 'not_yet'

/** นับหนึ่งต่อนักศึกษาหนึ่งคนในหนึ่งงาน */
export interface Work {
  expected: number
  submitted: number
  late: number
  missing: number
  not_yet: number
  passed: number
  failed: number
  waiting: number
  /** คน ไม่ใช่รายการ */
  students: number
  submitters: number
  average_percent: number | null
}

export interface SimilarityTotals {
  runs: number
  pairs: number
  high_percent: number
  identical: number
  unreviewed: number
  suspected: number
  notable: number
}

export interface Report {
  assignment_id: number
  assignment_title: string
  course_code: string
  course_name: string
  max_score: number
  status: string
  sections: { id: number; name: string; term: string }[]
  totals: Work
  average: number | null
  highest: number | null
  lowest: number | null
  distribution: number[]
  cases: { position: number; is_hidden: boolean; weight: number; passed: number; total: number }[]
  /** ว่างเมื่องานไม่ได้ใช้เกณฑ์แยกด้าน */
  components: { key: Component; weight: number; percent: number; count: number }[]
  similarity: SimilarityTotals
}

export interface ReportRow extends RosterRow {
  state: State
  components: Partial<Record<Component, number>> | null
  deducted: number | null
}

export interface MyReport {
  totals: Work
  items: {
    assignment_id: number
    course_code: string
    course_name: string
    title: string
    max_score: number
    due_at: string | null
    state: State
    submission_id: number | null
    attempts: number
    submitted_at: string | null
    status: string | null
    score: number | null
  }[]
}

/** หนึ่งแถวในรายชื่อนักศึกษา */
export interface StudentRow {
  student: Student
  expected: number
  submitted: number
  passed: number
  average_percent: number | null
}

/** หน้าของนักศึกษาหนึ่งคนที่ผู้สอนและผู้ดูแลระบบเห็น */
export interface StudentReport {
  student: Student
  sections: { id: number; name: string; term: string; course_code: string; course_name: string }[]
  totals: Work
  work: (MyReport['items'][number] & { section_name: string; language: Language | null; tests_passed: number | null; tests_total: number | null; tests_percent: number | null })[]
  /** งานที่วิเคราะห์ความคล้ายแล้ว ศูนย์แปลว่ายังไม่รู้ */
  analysed: number
  similar: { id: number; assignment_id: number; assignment_title: string; language: Language; other: Member; level: Level | null; average: number | null; structure: number | null; is_identical: boolean; review: Review }[]
}

/** แถวของกราฟคะแนน เฉพาะงานที่มีคะแนนแล้ว */
export const scored = (items: MyReport['items']) => items.flatMap((item) => (item.score === null ? [] : [{ id: item.assignment_id, title: item.title, percent: (Number(item.score) / Number(item.max_score)) * 100, note: '' }]))

export interface ExportFile {
  id: number
  format: 'xlsx' | 'pdf'
  status: 'queued' | 'running' | 'done' | 'failed' | 'expired'
  title: string
  section_name: string | null
  created_at: string
  expires_at: string | null
  size: number | null
}

export interface Settings {
  submit_limit: number
  reminder_hours: number
  auto_similarity: boolean
  export_days: number
}

// ---------- การแจ้งเตือน ----------

export interface Notice {
  id: number
  kind: string
  target_id: number
  data: { assignment: string; course: string; attempt?: number; due_at?: string | null; language?: Language; failed?: boolean }
  created_at: string
  read_at: string | null
}

export interface Notices extends Page<Notice> {
  unread: number
}

/** กระดิ่งกับหน้ารวมใช้ event นี้บอกกันว่ามีรายการที่อ่านแล้ว */
export const NOTICES_READ = 'oj:notices-read'

/** ป้ายช่วงละ 10% ช่องว่างกว้างศูนย์หลังขีดให้ตัดบรรทัดได้บนมือถือ */
export const scoreRange = (step: number) => `${step * 10}–\u200b${step === 9 ? 100 : step * 10 + 9}`
