import { Link } from 'react-router'
import type { Submission } from '../api'
import { points } from '../judging'
import { LANGUAGES } from '../languages'
import { dateTime } from '../time'
import { LateBadge, ResultBadge } from './Badge'
import { OpenRow } from './OpenRow'

interface Props {
  items: Submission[]
  showStudent?: boolean
  /** อยู่ในหน้าของงานเดียวอยู่แล้ว จึงไม่ต้องบอกชื่องานซ้ำ */
  sameAssignment?: boolean
  /** การส่งที่เปิดดูอยู่ */
  current?: number
}

export function SubmissionLedger({ items, showStudent, sameAssignment, current }: Props) {
  return (
    <ul className="ledger">
      {items.map((item) => (
        <OpenRow as="li" key={item.id} to={item.id === current ? undefined : `/submissions/${item.id}`}>
          <div className="gutter">
            <small>ครั้งที่</small>
            <b>{item.attempt}</b>
          </div>
          <div className="line">
            {item.id === current ? <b>{dateTime(item.submitted_at)}</b> : (
              <Link to={`/submissions/${item.id}`}>{showStudent ? item.student.full_name : sameAssignment ? dateTime(item.submitted_at) : item.assignment_title}</Link>
            )}
            {sameAssignment ? (
              <small><span>{LANGUAGES[item.language].name}</span>{item.is_latest && <span>ครั้งล่าสุด</span>}</small>
            ) : (
              <small>
                <span>{item.course_code}</span>
                {showStudent && <span>{item.assignment_title}</span>}
                <span>{dateTime(item.submitted_at)}</span>
                <span>{LANGUAGES[item.language].name}</span>
              </small>
            )}
          </div>
          <div className="end">
            <div className="buttons">
              {item.is_late && <LateBadge />}
              <ResultBadge status={item.status} />
            </div>
            {item.score !== null && <small><b>{points(item.score)}</b> จาก {item.max_score}{item.outdated && ' (เกณฑ์เดิม)'}</small>}
          </div>
        </OpenRow>
      ))}
    </ul>
  )
}
