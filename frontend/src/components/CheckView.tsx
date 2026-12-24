import type { Check, Judge, Language, TestResult } from '../api'
import { hasChecker } from '../judging'
import { LANGUAGES } from '../languages'
import { useApi } from '../useApi'
import { Badge, ResultBadge } from './Badge'

export function JudgeOffline() {
  const { data } = useApi<Judge>('/judge')
  if (!data || data.online) return null
  return (
    <div className="note warn mb-4">
      <p><b>ตัวตรวจยังไม่ทำงาน</b> งานที่รออยู่จะไม่หาย และจะตรวจต่อเองเมื่อเปิดตัวตรวจ{import.meta.env.DEV && ' ให้รัน .\\start.cmd ในโฟลเดอร์หลักของโปรเจกต์'}</p>
    </div>
  )
}

function stage(check: Check, language: Language): string {
  if (check.status === 'compiling') return language === 'python' ? 'กำลังตรวจไวยากรณ์' : 'กำลังคอมไพล์'
  if (check.status !== 'running') return 'รอคิวตรวจ'
  return check.done_tests < check.total_tests ? `กำลังรันชุดที่ ${check.done_tests + 1} จาก ${check.total_tests}` : 'กำลังสรุปผล'
}

/** สถานะสดระหว่างรอผล */
export function CheckProgress({ check, language }: { check: Check | null; language: Language }) {
  if (!hasChecker(language)) {
    return (
      <div className="note mb-4">
        <p><b>ยังไม่มีตัวตรวจภาษา {LANGUAGES[language].name}</b> ระบบเก็บโค้ดไว้แล้ว และจะตรวจให้เมื่อเปิดใช้ตัวตรวจของภาษานี้</p>
      </div>
    )
  }
  const text = check ? stage(check, language) : 'รอคิวตรวจ'
  return (
    <>
      <JudgeOffline />
      <div className="progress-box mb-4">
        <p role="status">{text}</p>
        <progress aria-label="ความคืบหน้าการตรวจ" max={Math.max(check?.total_tests ?? 1, 1)} value={check?.status === 'running' ? check.done_tests : 0} />
      </div>
    </>
  )
}

/** ผลคอมไพล์และผลราย test case ข้อความจากโปรแกรมแสดงเป็นตัวอักษรเท่านั้น */
export function CheckResults({ check, timeLimitMs }: { check: Check; timeLimitMs?: number }) {
  const passed = check.results.filter((item) => item.verdict === 'accepted').length
  const broken = check.verdict === 'compile_error'
  return (
    <section className="block" aria-label="ผลตรวจ">
      {(check.results.length > 0 || broken) && (
        <h2 className="mb-3">{broken ? 'คอมไพล์ไม่ผ่าน' : `ผ่าน ${passed} จาก ${check.results.length} ชุด`}</h2>
      )}
      {check.compile_output && (
        <details className="case" open={broken}>
          <summary className="case-head"><h3>{broken ? 'ข้อความจากตัวแปลภาษา' : 'คำเตือนจากตัวแปลภาษา'}</h3></summary>
          <div className="case-data one"><Output bare label="ข้อความจากตัวแปลภาษา" text={check.compile_output} /></div>
        </details>
      )}
      {check.results.map((item) => <Result key={item.position} item={item} timeLimitMs={timeLimitMs} />)}
    </section>
  )
}

function Result({ item, timeLimitMs }: { item: TestResult; timeLimitMs?: number }) {
  const head = (
    <>
      <h3>ชุดที่ {item.position}</h3>
      <ResultBadge status={item.verdict} one />
      {item.is_hidden && <Badge icon="bi-eye-slash">ชุดที่ซ่อน</Badge>}
      <span>น้ำหนัก {item.weight}</span>
      {item.verdict !== 'time_limit' && item.time_ms !== null && <span>{(item.time_ms / 1000).toFixed(2)} วินาที</span>}
      {item.verdict === 'time_limit' && timeLimitMs && item.time_ms !== null && <span>เกิน {timeLimitMs / 1000} วินาที</span>}
      {item.memory_kb !== null && <span>{(item.memory_kb / 1024).toFixed(1)} MB</span>}
    </>
  )
  if (item.output === null) return <div className="case"><div className="case-head">{head}</div></div>
  return (
    <details className="case" open={item.verdict !== 'accepted'}>
      <summary className="case-head">{head}</summary>
      <div className="case-data three">
        <Output label="ข้อมูลเข้า" text={item.input_data} />
        <Output label="ผลลัพธ์ที่ถูกต้อง" text={item.expected_output} />
        <Output label="ผลลัพธ์จากโปรแกรม" text={item.output} />
      </div>
      {item.error_output && <div className="case-data one"><Output label="ข้อความผิดพลาด (stderr)" text={item.error_output} /></div>}
    </details>
  )
}

/** bare ใช้เมื่อหัวข้อด้านบนบอกชื่ออยู่แล้ว */
function Output({ label, text, bare }: { label: string; text: string | null; bare?: boolean }) {
  return <div>{!bare && <h4>{label}</h4>}<pre tabIndex={0} role="group" aria-label={label}>{text || '(ไม่มี)'}</pre></div>
}
