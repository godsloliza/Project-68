import type { Analysis, Issue } from '../api'
import { RULES, subject } from '../ruleText'

interface Props {
  analysis: Analysis
  /** งานนี้ให้น้ำหนักด้านคุณภาพ */
  counted?: boolean
  onOpen: (issue: Issue) => void
}

/** คำแนะนำคุณภาพโค้ด ข้อความจากเครื่องมือแสดงเป็นตัวอักษรเท่านั้น */
export function Advice({ analysis, counted, onOpen }: Props) {
  const { status, tool, version, issues } = analysis
  const paths = [...new Set(issues.map((issue) => issue.path))]
  return (
    <section className="block" data-aos="fade-up" aria-labelledby="advice-title">
      <h2 id="advice-title">คำแนะนำคุณภาพโค้ด{issues.length > 0 && ` ${issues.length} ข้อ`}</h2>
      <p className="form-text mb-3" role="status">
        {status === 'done'
          ? `${issues.length ? (counted ? 'มีผลต่อคะแนนด้านคุณภาพ' : 'ไม่มีผลต่อคะแนน') : 'ไม่พบสิ่งที่ควรแก้'} ตรวจด้วย ${tool} ${version}`
          : status === 'failed'
            ? 'วิเคราะห์โค้ดชุดนี้ไม่สำเร็จ ไม่มีผลต่อคะแนน'
            : 'กำลังวิเคราะห์ ไม่มีผลต่อคะแนน'}
      </p>
      {paths.map((path) => (
        <div key={path} className="advice">
          {paths.length > 1 && <h3>{path}</h3>}
          <ul>
            {issues.filter((issue) => issue.path === path).map((issue) => (
              <li key={`${issue.line} ${issue.rule} ${issue.message}`}>
                <button type="button" onClick={() => onOpen(issue)}>
                  บรรทัด {issue.line}<span className="visually-hidden"> ดูในไฟล์ {issue.path}</span>
                </button>
                <span>{text(issue)}</span>
                <code>{issue.rule}</code>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}

function text({ rule, message }: Issue) {
  if (!RULES[rule]) return <span lang="en">{message}</span>
  const name = subject(message)
  return <>{RULES[rule]}{name && <> <code>{name}</code></>}</>
}
