import type { Assignment, Phase } from '../api'

type Tone = 'plain' | 'good' | 'wait' | 'warn' | 'bad'

/** ทุกป้ายมีไอคอนและข้อความ ไม่ใช้สีบอกความหมายอย่างเดียว */
export function Badge({ tone = 'plain', icon, children }: { tone?: Tone; icon: string; children: string }) {
  return (
    <span className={`badge-x ${tone}`}>
      <i className={`bi ${icon}`} aria-hidden="true" />
      {children}
    </span>
  )
}

export const ClosedBadge = () => <Badge icon="bi-lock">ปิดแล้ว</Badge>
export const LateBadge = () => <Badge tone="warn" icon="bi-clock-history">ส่งช้า</Badge>

const STATUS = {
  draft: <Badge icon="bi-pencil">ฉบับร่าง</Badge>,
  published: <Badge tone="good" icon="bi-broadcast">เผยแพร่แล้ว</Badge>,
  closed: <ClosedBadge />,
}
export const StatusBadge = ({ status }: { status: Assignment['status'] }) => STATUS[status]

const PHASES = {
  upcoming: <Badge icon="bi-calendar">ยังไม่เปิดรับ</Badge>,
  open: <Badge tone="good" icon="bi-unlock">เปิดรับ</Badge>,
  late: <Badge tone="warn" icon="bi-clock-history">รับส่งช้า</Badge>,
  ended: <Badge icon="bi-lock">ปิดรับแล้ว</Badge>,
}
export const PhaseBadge = ({ phase }: { phase: Phase }) => PHASES[phase]

const RESULTS: Record<string, [Tone, string, string]> = {
  queued: ['wait', 'bi-hourglass', 'รอตรวจ'],
  accepted: ['good', 'bi-check-circle', 'ผ่านทุกชุด'],
  wrong_answer: ['bad', 'bi-x-circle', 'คำตอบไม่ตรง'],
  compile_error: ['bad', 'bi-code-slash', 'คอมไพล์ไม่ผ่าน'],
  runtime_error: ['bad', 'bi-exclamation-octagon', 'โปรแกรมหยุดผิดปกติ'],
  time_limit: ['bad', 'bi-stopwatch', 'ใช้เวลาเกินกำหนด'],
  memory_limit: ['bad', 'bi-memory', 'หน่วยความจำเกินกำหนด'],
  output_limit: ['bad', 'bi-file-earmark-x', 'พิมพ์ผลลัพธ์มากเกินไป'],
  system_error: ['warn', 'bi-tools', 'ระบบขัดข้อง'],
}
/** one ใช้กับผลของ test case ชุดเดียว */
export function ResultBadge({ status, one }: { status: string; one?: boolean }) {
  const [tone, icon, text] = RESULTS[status] ?? ['plain', 'bi-dash-circle', status]
  return <Badge tone={tone} icon={icon}>{one && status === 'accepted' ? 'ผ่าน' : text}</Badge>
}
