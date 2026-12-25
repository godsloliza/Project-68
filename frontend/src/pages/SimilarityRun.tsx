import { useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Art } from '../components/Art'
import { Badge } from '../components/Badge'
import { FilterBar } from '../components/FilterBar'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { LevelBadge, RunBadge, SignalNote } from '../components/Similarity'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { LANGUAGES } from '../languages'
import { scoreRange } from '../report'
import { LEVELS, nameOf, NOTHING_FOUND, RUN_ERRORS, similar, structure, type Level, type Member, type MemberState, type Pair, type Review, type RunDetail } from '../similarity'
import { dateTime } from '../time'
import { useApi } from '../useApi'

const REVIEWS: Record<Review, [string, 'plain' | 'good' | 'warn', string]> = {
  new: ['ยังไม่พิจารณา', 'plain', 'bi-circle'],
  cleared: ['ดูแล้ว ไม่มีข้อสังเกต', 'good', 'bi-check-circle'],
  suspected: ['ควรคุยเพิ่มเติม', 'warn', 'bi-chat-left-text'],
}
const READ: Record<MemberState, string> = { ok: 'อ่านได้ครบ', short: 'อ่านได้ครบ', partial: 'อ่านได้บางส่วน', unparsable: 'อ่านไม่ออก', too_large: 'ไม่ได้อ่าน' }

/** บอกแยกทีละวิธี เพราะโค้ดที่วิธีหนึ่งอ่านไม่ออก อีกวิธีอาจอ่านได้ครบ */
function problem({ state, structure: tree }: RunDetail['problems'][number]): string {
  if (state === 'too_large') return 'วิเคราะห์ไม่ได้ โค้ดใหญ่เกิน 256 KB'
  if (state === 'short' && (tree === 'ok' || tree === null)) return 'โค้ดสั้น เทียบแล้วไม่มีความหมาย'
  const parts = [`ลำดับคำสั่ง ${READ[state]}`]
  if (tree) parts.push(`โครงสร้าง ${READ[tree]}`)
  return `${parts.join(', ')} ค่าของวิธีที่อ่านไม่ครบอาจต่ำกว่าจริง`
}

/** ต่ำกว่านี้พบได้ทั่วไปในโค้ดที่เขียนแยกกัน เลือกดูทุกค่าได้ */
const START = 30

export function SimilarityRun() {
  const { id } = useParams()
  const { data, error, status, retry } = useApi<RunDetail>(`/similarity/runs/${id}`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return <View key={data.id} run={data} />
}

const Who = ({ member }: { member: Member }) => (
  <>{nameOf(member)}<small>{[member.student?.student_code ?? member.student?.email, member.section_name && `กลุ่ม ${member.section_name}`].filter(Boolean).join(' ')}</small></>
)

function View({ run }: { run: RunDetail }) {
  const [group, setGroup] = useState<'notable' | 'all' | 'similar' | 'identical' | 'short' | Level>(run.has_levels ? 'notable' : run.groups.similar || !run.groups.short ? 'similar' : 'short')
  const [minimum, setMinimum] = useState(START)
  const [section, setSection] = useState('')
  const [review, setReview] = useState('')
  const [sort, setSort] = useState(run.has_levels ? 'level' : 'average')
  const list = useRef<HTMLElement>(null)
  const query = new URLSearchParams({ group, sort })
  if (group === 'similar' && minimum) query.set('minimum', String(minimum))
  if (section) query.set('section', section)
  if (review) query.set('review', review)
  const path = `/similarity/runs/${run.id}/pairs?${query}`
  const language = LANGUAGES[run.language].name

  return (
    <>
      <PageHeader
        title={`ความคล้ายของโค้ด ${language}`}
        badge={<RunBadge run={run} />}
        description={`${run.finished_at ? `วิเคราะห์เมื่อ ${dateTime(run.finished_at)} ` : ''}จากการส่งครั้งล่าสุดของ ${run.submissions} คน`}
        crumbs={[{ to: '/assignments', label: 'งาน' }, { to: `/assignments/${run.assignment_id}?tab=similarity`, label: run.assignment_title }]}
      />
      {run.error && <div className="note warn mb-4"><p>{RUN_ERRORS[run.error] ?? RUN_ERRORS.system}</p></div>}
      {run.outdated && <div className="note warn mb-4"><p><b>ควรวิเคราะห์ใหม่</b> มีการส่งใหม่หรือเปลี่ยนโค้ดตั้งต้นหลังจากวิเคราะห์ <Link to={`/assignments/${run.assignment_id}?tab=similarity`}>กลับไปวิเคราะห์ใหม่</Link></p></div>}
      <SignalNote />
      {run.has_levels ? (
        <section className="mb-4" aria-label="สรุปตามระดับ">
          {run.notable === 0 && (
            <div className="found-none"><Art name="done" />
              <div><b>{NOTHING_FOUND}</b><p>{run.problems.length ? `เทียบแล้ว ${run.submissions} คน แต่อ่านโค้ดได้ไม่เต็มที่ ${run.problems.length} คน ดูรายชื่อได้ด้านล่าง` : `เทียบโค้ดของ ${run.submissions} คนครบทุกคู่แล้ว`}</p></div>
            </div>
          )}
          <div className="levels" role="group" aria-label="กรองตามระดับ">
            {(Object.keys(LEVELS) as Level[]).map((level) => (
              <button key={level} type="button" className={level} aria-pressed={group === level} onClick={() => setGroup(group === level ? 'notable' : level)}>
                <span><i className={`bi ${LEVELS[level].icon}`} aria-hidden="true" /> {LEVELS[level].name}</span>
                <b>{run.levels[level]} <small>คู่</small></b>
                <small>{LEVELS[level].help}</small>
              </button>
            ))}
          </div>
        </section>
      ) : run.status === 'done' && <div className="note mb-4"><p>ผลนี้วิเคราะห์ก่อนมีการจัดระดับ <Link to={`/assignments/${run.assignment_id}?tab=similarity`}>วิเคราะห์ใหม่</Link>เพื่อดูระดับและเหตุผล</p></div>}
      <section className="mb-4" ref={list}>
        <h2 className="mb-3">คู่ที่คล้ายที่สุด</h2>
        <FilterBar>
          <select className="form-select" aria-label="ชนิดของคู่" value={group} onChange={(event) => setGroup(event.target.value as typeof group)}>
            {run.has_levels && <option value="notable">คู่ที่ควรเปิดดู {run.notable} คู่</option>}
            {run.has_levels && (Object.keys(LEVELS) as Level[]).map((level) => <option key={level} value={level}>{LEVELS[level].name} {run.levels[level]} คู่</option>)}
            <option value="all">ทุกคู่ที่พบความเหมือน</option>
            <option value="similar">จัดอันดับได้ {run.groups.similar} คู่</option>
            <option value="identical">ไฟล์เหมือนกันทุกตัวอักษร {run.groups.identical} คู่</option>
            <option value="short">โค้ดสั้น {run.groups.short} คู่</option>
          </select>
          {group === 'similar' && (
            <select className="form-select" aria-label="ความคล้ายขั้นต่ำ" value={minimum} onChange={(event) => setMinimum(Number(event.target.value))}>
              {Array.from({ length: 10 }, (_, step) => step * 10).map((value) => <option key={value} value={value}>{value ? `ตั้งแต่ ${value}%` : 'ทุกค่า'}</option>)}
            </select>
          )}
          {run.sections.length > 1 && (
            <select className="form-select" aria-label="กลุ่มเรียน" value={section} onChange={(event) => setSection(event.target.value)}>
              <option value="">ทุกกลุ่ม</option>
              {run.sections.map((name) => <option key={name} value={name}>กลุ่ม {name}</option>)}
            </select>
          )}
          <select className="form-select" aria-label="ผลการพิจารณา" value={review} onChange={(event) => setReview(event.target.value)}>
            <option value="">ทุกผลการพิจารณา</option>
            {Object.entries(REVIEWS).map(([value, [label]]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <select className="form-select" aria-label="เรียงตาม" value={sort} onChange={(event) => setSort(event.target.value)}>
            {run.has_levels && <option value="level">เรียงตามระดับ</option>}
            <option value="average">เรียงตามลำดับคำสั่ง (เฉลี่ย)</option>
            <option value="maximum">เรียงตามลำดับคำสั่ง (สูงสุด)</option>
            {run.structure_version && <option value="structure">เรียงตามโครงสร้าง</option>}
          </select>
        </FilterBar>
        {group === 'short' && <div className="note warn mb-4"><p>โค้ดที่เขียนเองสั้นกว่า {run.short_tokens} หน่วยมักเหมือนกันเพราะเขียนได้แบบเดียว จึงไม่จัดอันดับรวมกับคู่อื่น</p></div>}
        <PagedList<Pair> key={path} path={path} unit="คู่" empty={group === 'similar' && minimum && run.groups.similar
          ? <EmptyState art="search" title={`ไม่มีคู่ที่คล้ายกันตั้งแต่ ${minimum}% ตามตัวกรองนี้`} action={<button type="button" className="btn btn-quiet" onClick={() => setMinimum(0)}>ดูทุกค่า</button>} />
          : group === 'notable' && run.notable === 0 ? <EmptyState art="done" title={NOTHING_FOUND} action={<button type="button" className="btn btn-quiet" onClick={() => setGroup('all')}>ดูทุกคู่</button>} />
          : <EmptyState art="search" title="ไม่มีคู่ที่ตรงกับตัวกรองนี้" />}>
          {(pairs) => <Pairs items={pairs} />}
        </PagedList>
      </section>
      <div className="split">
        <div>
          <section className="panel">
            <h2>จำนวนคู่ในแต่ละช่วงความคล้าย</h2>
            {run.distribution.every((count) => count === 0) ? <p className="mb-0">ไม่มีคู่ที่ยาวพอจะเทียบลำดับคำสั่ง</p> : <Distribution counts={run.distribution} minimum={group === 'similar' ? minimum : 0} onPick={(value) => { setGroup('similar'); setMinimum(value); list.current?.scrollIntoView({ block: 'start' }) }} />}
          </section>
          <section className="panel">
            <h2>วิธีวิเคราะห์</h2>
            <dl className="facts">
              <dt>ลำดับคำสั่ง (token)</dt><dd>JPlag {run.tool_version} นับช่วงที่ตรงกันติดต่อกันตั้งแต่ {run.min_tokens} หน่วย</dd>
              <dt>โครงสร้าง (AST)</dt><dd>{run.structure_version ? `tree-sitter ${run.structure_version} นับกิ่งที่เหมือนกันตั้งแต่ ${run.min_nodes} โหนด` : 'ผลนี้ยังไม่มี วิเคราะห์ใหม่เพื่อเทียบ'}</dd>
              <dt>โค้ดตั้งต้น</dt><dd>{run.has_base_code ? 'ตัดออกแล้ว' : 'ไม่มี'}</dd>
            </dl>
            <p className="form-text">ลำดับคำสั่งอ่านโปรแกรมเป็นลำดับของ token แล้วหาช่วงที่เรียงเหมือนกัน ค่าเฉลี่ยเทียบกับโค้ดทั้งสองฝั่ง ค่าสูงสุดเทียบกับฝั่งที่สั้นกว่า</p>
            <p className="form-text">โครงสร้างอ่านโปรแกรมเป็นต้นไม้ของคำสั่งที่ซ้อนกัน (AST) แล้วหากิ่งที่เหมือนกัน ค่าคือส่วนของโค้ดทั้งสองฝั่งที่อยู่ในกิ่งที่ตรงกัน</p>
            {run.has_levels && <p className="form-text">ระดับดูทั้งสองวิธีร่วมกับคำสั่งที่เหมือนกันเมื่อไม่ดูชื่อ โดยไม่นับส่วนที่คนอื่นอย่างน้อยครึ่งห้องเขียนเหมือนกัน (ห้องเล็กต้องมีอย่างน้อย 3 คน) จึงแยกพื้นฐานร่วมออกจากส่วนที่เหมือนกันเฉพาะคู่</p>}
            <p className="form-text mb-0">ทั้งสองวิธีไม่สนใจชื่อตัวแปร ค่าคงที่ คอมเมนต์ และช่องว่าง และไม่นำมารวมเป็นคะแนนเดียว ตัวกรองขั้นต่ำนับคู่ที่ถึงเกณฑ์ในวิธีใดวิธีหนึ่ง</p>
          </section>
        </div>
        <div>
          {run.clusters.length > 0 && (
            <section className="panel">
              <h2>กลุ่มที่คล้ายกันหลายคน</h2>
              <ul className="clusters">
                {run.clusters.map((cluster, index) => (
                  <li key={index}>
                    <b>{cluster.members.length} คน เฉลี่ย {Math.round(cluster.average)}%</b>
                    <span>{cluster.members.map((member) => `${nameOf(member)}${member.student ? '' : ` ${member.section_name ?? ''}`}`).join(', ')}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {run.problems.length > 0 && (
            <section className="panel">
              <h2>อ่านได้ไม่เต็มที่ {run.problems.length} คน</h2>
              <ul className="clusters">
                {run.problems.map((item, index) => (
                  <li key={index}>{item.submission_id ? <Link to={`/submissions/${item.submission_id}`}>{nameOf(item)}</Link> : <b>{nameOf(item)}</b>}<span>{problem(item)}</span></li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </>
  )
}

/** กดแท่งเพื่อดูคู่ตั้งแต่ช่วงนั้นขึ้นไป */
function Distribution({ counts, minimum, onPick }: { counts: number[]; minimum: number; onPick: (minimum: number) => void }) {
  const most = Math.max(...counts, 1)
  return (
    <figure className="spread">
      <div role="group" aria-label="จำนวนคู่ในแต่ละช่วงความคล้าย">
        {counts.map((count, step) => (
          <button key={step} type="button" aria-pressed={minimum === step * 10 && minimum > 0} className={step * 10 >= minimum ? 'in' : undefined} onClick={() => onPick(minimum === step * 10 ? 0 : step * 10)}>
            <b>{count || ''}<span className="visually-hidden">{count ? ' คู่ ' : 'ไม่มีคู่ '}ตั้งแต่ </span></b>
            <i style={{ height: `${count ? Math.max((count / most) * 100, 2) : 0}%` }} />
            <span className="tick">{scoreRange(step)}<span className="visually-hidden">%</span></span>
          </button>
        ))}
      </div>
      <figcaption>ความคล้ายเฉลี่ยของลำดับคำสั่ง (%) ตัวเลขบนแท่งคือจำนวนคู่ กดแท่งเพื่อกรองตั้งแต่ค่านั้นขึ้นไป</figcaption>
    </figure>
  )
}

function Pairs({ items }: { items: Pair[] }) {
  return (
    <div className="sheet">
      <table className="rows">
        <thead>
          <tr>
            <th scope="col">คู่</th>
            <th scope="col">ระดับ</th>
            <th scope="col">ลำดับคำสั่ง</th>
            <th scope="col">โครงสร้าง</th>
            <th scope="col">การพิจารณา</th>
            <th scope="col"><span className="visually-hidden">เปิดดู</span></th>
          </tr>
        </thead>
        <tbody>
          {items.map((pair) => {
            const [label, tone, icon] = REVIEWS[pair.review]
            return (
              <OpenRow key={pair.id} to={`/similarity/pairs/${pair.id}`}>
                <td data-label="คู่" className="pair"><div><Who member={pair.first} /></div><div><Who member={pair.second} /></div></td>
                <td data-label="ระดับ"><LevelBadge level={pair.level} /></td>
                <td data-label="ลำดับคำสั่ง"><b>{similar(pair, 'average')}</b>{pair.maximum !== null && <small>สูงสุด {similar(pair, 'maximum')}</small>}{pair.is_partial && pair.average! >= 1 && <small>ตรวจได้ไม่ครบ</small>}{pair.is_identical && <small>ไฟล์เหมือนกัน</small>}</td>
                <td data-label="โครงสร้าง"><b>{structure(pair)}</b>{pair.structure_partial && pair.structure! >= 1 && <small>ตรวจได้ไม่ครบ</small>}</td>
                <td data-label="การพิจารณา"><Badge tone={tone} icon={icon}>{label}</Badge></td>
                <td className="actions"><div><Link className="btn btn-quiet btn-sm" to={`/similarity/pairs/${pair.id}`}>เทียบโค้ด<span className="visually-hidden">ของ {nameOf(pair.first)} กับ {nameOf(pair.second)}</span></Link></div></td>
              </OpenRow>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
