import { Link } from 'react-router'
import type { Assignment } from '../api'
import { courseTitle } from '../course'
import { points } from '../judging'
import { clock, dayMonth, SOON, timeLeft } from '../time'
import { useNow } from '../useNow'
import { Badge, PhaseBadge, ResultBadge } from './Badge'
import { OpenRow } from './OpenRow'

/** รายการงานของนักศึกษา กำหนดส่งอยู่ในช่องซ้ายเสมอ */
export function Agenda({ items }: { items: Assignment[] }) {
  const now = useNow()
  return (
    <ul className="ledger">
      {items.map((item) => {
        const accepting = item.phase === 'open' || item.phase === 'late'
        const deadline = item.phase === 'late' ? item.late_until : item.due_at
        const soon = accepting && item.attempts === 0 && deadline !== null && new Date(deadline).getTime() - now < SOON
        return (
          <OpenRow as="li" key={item.id} to={`/assignments/${item.id}`}>
            <div className={soon ? 'gutter soon' : 'gutter'}>
              {deadline ? <><b>{dayMonth(deadline)}</b><small>{clock(deadline)} น.</small></> : <small>ไม่มีกำหนด</small>}
            </div>
            <div className="line">
              <Link to={`/assignments/${item.id}`}>{item.title}</Link>
              <small>
                <span>{courseTitle(item.course_code, item.course_name)}</span>
                {accepting && deadline && <span>{timeLeft(deadline, now)}</span>}
              </small>
            </div>
            <div className="end">
              {item.last_status
                ? <><ResultBadge status={item.last_status} /><small>{item.score === null ? `ส่งแล้ว ${item.attempts} ครั้ง` : <><b>{points(item.score)}</b> จาก {item.max_score}</>}</small></>
                : item.phase === 'ended' ? <Badge tone="bad" icon="bi-x-circle">ขาดส่ง</Badge>
                : item.phase && <PhaseBadge phase={item.phase} />}
            </div>
          </OpenRow>
        )
      })}
    </ul>
  )
}
