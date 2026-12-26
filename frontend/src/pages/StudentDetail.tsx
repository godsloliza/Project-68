import type { ReactElement } from 'react'
import { Link, useParams } from 'react-router'
import { AI_REVIEWS, aiWaiting, compared, type AiRow } from '../ai'
import type { Submission } from '../api'
import { AI_TITLE, AiBadge, StyleCell, TraceCell, WhyNotCompared } from '../components/AiCheck'
import { Avatar } from '../components/Avatar'
import { Badge, LateBadge, ResultBadge } from '../components/Badge'
import { Meter, WorkScores, WorkShare } from '../components/Charts'
import { Tiles } from '../components/Console'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { LevelBadge, SignalNote } from '../components/Similarity'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { courseName } from '../course'
import { isPending, points } from '../judging'
import { LANGUAGES } from '../languages'
import { scored, type State, type StudentReport } from '../report'
import { nameOf, NOTHING_FOUND } from '../similarity'
import { dateTime } from '../time'
import { useApi } from '../useApi'

const STATES: Record<State, ReactElement> = {
  on_time: <Badge tone="good" icon="bi-check-circle">ส่งแล้ว</Badge>,
  late: <LateBadge />,
  missing: <Badge tone="bad" icon="bi-x-circle">ขาดส่ง</Badge>,
  not_yet: <Badge icon="bi-circle">ยังไม่ส่ง</Badge>,
}

const percent = (value: number | null) => (value === null ? '-' : `${Math.round(value)}%`)

/** ทุกอย่างของนักศึกษาหนึ่งคนเท่าที่ผู้ดูมีสิทธิ์เห็น */
export function StudentDetail() {
  const { id } = useParams()
  const { data, error, status, retry } = useApi<StudentReport>(`/students/${id}`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return <View key={data.student.id} {...data} />
}

function View({ student, sections, totals, work, analysed, similar }: StudentReport) {
  return (
    <>
      <PageHeader
        title={student.full_name}
        badge={!student.is_active && <Badge icon="bi-slash-circle">บัญชีปิดใช้งาน</Badge>}
        crumbs={[{ to: '/courses', label: 'รายวิชา' }]}
      />
      <section className="panel person mb-4" aria-label="ข้อมูลนักศึกษา">
        <Avatar person={student} large />
        <dl className="facts">
          <dt>รหัสนักศึกษา</dt><dd>{student.student_code ?? 'ไม่ได้ระบุ'}</dd>
          <dt>อีเมล</dt><dd>{student.email}</dd>
          <dt>กลุ่มเรียน</dt>
          <dd>{sections.length === 0 ? 'ไม่ได้อยู่ในกลุ่มที่คุณดูแลแล้ว' : sections.map((section) => <span className="d-block" key={section.id}><Link to={`/sections/${section.id}`}>{section.course_code} กลุ่ม {section.name}</Link> <small>{courseName(section.course_code, section.course_name)} ภาคเรียน {section.term}</small></span>)}</dd>
        </dl>
      </section>
      <Tiles flat items={[
        { label: 'งานที่ส่งแล้ว', value: `${totals.submitted}/${totals.expected}`, icon: 'bi-send-check' },
        { label: 'คะแนนเฉลี่ย', value: percent(totals.average_percent), icon: 'bi-bullseye' },
        { label: 'ผ่านทุกชุดทดสอบ', value: totals.passed, unit: 'งาน', icon: 'bi-check-circle' },
        { label: 'ยังไม่ผ่านทุกชุด', value: totals.failed, unit: 'งาน', icon: 'bi-x-circle' },
        { label: 'คู่ที่โค้ดคล้ายกัน', unit: 'คู่', value: analysed ? similar.length : 'ยังไม่วิเคราะห์', icon: 'bi-files', alert: similar.length > 0 },
      ]} />

      <section className="block">
        <h2 className="mb-3">งานและคะแนน</h2>
        {work.length === 0 ? <EmptyState art="people" title="ยังไม่มีงานที่เปิดให้นักศึกษาคนนี้" /> : (
          <div className="sheet">
            <table className="rows">
              <thead><tr><th scope="col">งาน</th><th scope="col">การส่ง</th><th scope="col">ผลตรวจ</th><th scope="col">ความถูกต้อง</th><th scope="col">คะแนน</th><th scope="col"><span className="visually-hidden">เปิดดู</span></th></tr></thead>
              <tbody>
                {work.map((item) => (
                  <OpenRow key={`${item.assignment_id}/${item.section_name}`} to={item.submission_id ? `/submissions/${item.submission_id}` : `/assignments/${item.assignment_id}`}>
                    <td data-label="งาน"><Link to={`/assignments/${item.assignment_id}`}>{item.title}</Link><small>{item.course_code} กลุ่ม {item.section_name}</small></td>
                    <td data-label="การส่ง">{STATES[item.state]}{item.submitted_at && <small>{dateTime(item.submitted_at)} รวม {item.attempts} ครั้ง</small>}</td>
                    <td data-label="ผลตรวจ">{item.status ? <ResultBadge status={item.status} /> : '-'}</td>
                    <td data-label="ความถูกต้อง" className="wide-cell">{item.tests_percent === null ? '-' : <Meter label={percent(item.tests_percent)} text={`ผ่าน ${item.tests_passed} จาก ${item.tests_total} ชุด`} value={item.tests_percent} />}</td>
                    <td data-label="คะแนน"><b>{item.score === null ? '-' : points(item.score)}</b>{item.score !== null && ` / ${item.max_score}`}</td>
                    <td className="actions"><div>{item.submission_id && <Link className="btn btn-quiet btn-sm" to={`/submissions/${item.submission_id}`}>ดูโค้ด<span className="visually-hidden">ของงาน {item.title}</span></Link>}</div></td>
                  </OpenRow>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="form-text">ความถูกต้องคิดจากน้ำหนักของชุดทดสอบที่ผ่านในการส่งครั้งล่าสุด ส่วนคะแนนรวมเกณฑ์อื่นและการหักส่งช้าแล้ว</p>
      </section>

      <div className="split">
        <section className="block">
          <h2 className="mb-3">ประวัติการส่งทั้งหมด</h2>
          <PagedList<Submission> path={`/submissions?user_id=${student.id}`} pending={isPending} empty={<EmptyState title="ยังไม่เคยส่งโค้ด" />}>
            {(items) => <SubmissionLedger items={items} />}
          </PagedList>
        </section>
        <div>
          <section className="panel">
            <h2>สรุปการส่ง</h2>
            <WorkShare work={totals} unit="งาน" />
          </section>
          {scored(work).length > 0 && (
            <section className="panel">
              <h2>คะแนนของแต่ละงาน</h2>
              <WorkScores caption="ร้อยละของคะแนนเต็ม จากการส่งครั้งล่าสุด" items={scored(work)} />
            </section>
          )}
          <section className="panel">
            <h2>ความคล้ายของโค้ด</h2>
            {similar.length === 0 ? <p>{analysed ? NOTHING_FOUND : 'งานของนักศึกษาคนนี้ยังไม่ได้วิเคราะห์ความคล้าย'}</p> : (
              <ul className="clusters mb-3">
                {similar.map((pair) => (
                  <li key={pair.id}>
                    <Link to={`/similarity/pairs/${pair.id}`}>{pair.assignment_title} กับ {nameOf(pair.other)}</Link>
                    <span>{LANGUAGES[pair.language].name} ลำดับคำสั่ง {percent(pair.average)} โครงสร้าง {percent(pair.structure)}</span>
                    <LevelBadge level={pair.level} />
                  </li>
                ))}
              </ul>
            )}
            <p className="form-text mb-0">{analysed ? `จากการวิเคราะห์ล่าสุด ${analysed} งาน จากที่ส่งแล้ว ${totals.submitted} งาน` : 'เริ่มวิเคราะห์ได้ในแท็บความคล้ายของโค้ดของแต่ละงาน'}</p>
          </section>
          <section className="panel">
            <h2>{AI_TITLE}</h2>
            <PagedList<AiRow> path={`/ai-checks?user_id=${student.id}`} pending={aiWaiting} empty={<p>งานของนักศึกษาคนนี้ยังไม่ได้ตรวจ</p>}>
              {(items) => (
                <>
                {items.some((item) => item.status === 'done' && !compared(item.style)) && <WhyNotCompared />}
                <ul className="clusters mb-3">
                  {items.map((item) => (
                    <li key={item.submission_id}>
                      <Link to={`/submissions/${item.submission_id}`}>{item.assignment_title}</Link>
                      <span>{LANGUAGES[item.language].name}{item.level && ` ค่าประมาณ ${percent(item.percent)}`}{item.review !== 'new' && ` ${AI_REVIEWS[item.review]}`}</span>
                      {aiWaiting(item) ? <span>รอตรวจ</span> : item.status === 'failed' ? <span>ตรวจไม่สำเร็จ</span> : (
                        <>
                          <span>ข้อความจากการคุยกับ AI: <TraceCell item={item} /></span>
                          <span>สไตล์: <StyleCell item={item} /></span>
                        </>
                      )}
                      {item.level && <AiBadge level={item.level} policy={item.policy} />}
                    </li>
                  ))}
                </ul>
                </>
              )}
            </PagedList>
            <p className="form-text mb-0">ไม่ใช่หลักฐาน และไม่มีผลต่อคะแนน การไม่พบอะไรไม่ได้แปลว่าไม่ได้ใช้ AI</p>
          </section>
        </div>
      </div>
      {similar.length > 0 && <SignalNote />}
    </>
  )
}
