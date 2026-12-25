import { useMemo, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { toast } from '../alerts'
import { api, errorText } from '../api'
import { Badge } from '../components/Badge'
import { Area } from '../components/Field'
import { Code } from '../components/LazyCode'
import { PageHeader } from '../components/PageHeader'
import { Meter } from '../components/Charts'
import { LevelBadge, SignalNote } from '../components/Similarity'
import { ErrorState, Loading } from '../components/States'
import { LANGUAGES } from '../languages'
import { nameOf, partnerLine, reasons, similar, structure, type Block, type Match, type PairDetail, type Side } from '../similarity'
import { dateTime } from '../time'
import { useApi } from '../useApi'

type Which = 'first' | 'second'
const span = (match: Match, side: Which): Block => ({ id: 1, start: match[`${side}_start`], end: match[`${side}_end`] })
const across = (match: Match, from: Which, line: number) => partnerLine(line, [span(match, from)], [span(match, other(from))])
const other = (side: Which): Which => (side === 'first' ? 'second' : 'first')

export function SimilarityPair() {
  const { id } = useParams()
  const { data, error, status, retry, reload } = useApi<PairDetail>(`/similarity/pairs/${id}`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={10} />
  return <View key={data.id} pair={data} reload={reload} />
}

function View({ pair, reload }: { pair: PairDetail; reload: () => void }) {
  const run = `/similarity/${pair.run.id}`
  return (
    <>
      <PageHeader
        title="เทียบโค้ด"
        badge={<>
          {pair.level && <LevelBadge level={pair.level} />}
          {pair.is_identical && <Badge tone="warn" icon="bi-files">ไฟล์เหมือนกันทุกตัวอักษร</Badge>}
          {pair.is_partial && <Badge tone="warn" icon="bi-exclamation-triangle">ตรวจได้ไม่ครบ</Badge>}
          {pair.is_short && <Badge icon="bi-dash-circle">โค้ดสั้น</Badge>}
        </>}
        description={`${nameOf(pair.first)} กับ ${nameOf(pair.second)} ลำดับคำสั่งตรงกันเฉลี่ย ${similar(pair, 'average')} สูงสุด ${similar(pair, 'maximum')}${pair.structure === null ? '' : ` โครงสร้างตรงกัน ${structure(pair)}`}`}
        crumbs={[{ to: `/assignments/${pair.run.assignment_id}?tab=similarity`, label: pair.assignment_title }, { to: run, label: `ความคล้ายของโค้ด ${LANGUAGES[pair.run.language].name}` }]}
      />
      <SignalNote />
      {pair.is_short && <div className="note warn mb-4"><p>โค้ดสั้นมาก ความเหมือนอาจเกิดจากโจทย์ที่เขียนได้แบบเดียว</p></div>}
      {pair.average === null && pair.structure !== null && <div className="note mb-4"><p>JPlag อ่านโค้ดของคู่นี้ไม่ออก ส่วนที่ระบายสีจึงมาจากการเทียบโครงสร้าง</p></div>}
      <Why pair={pair} />
      <Compare pair={pair} />
      <Decision key={pair.reviewed_at} pair={pair} reload={reload} />
    </>
  )
}

const SHOWN = { token: 'ช่วงที่ JPlag พบ', structure: 'ช่วงที่โครงสร้างตรงกัน', statements: 'คำสั่งที่เหมือนกันเมื่อไม่ดูชื่อ' }

/** เหตุผลของระดับ และหลักฐานที่ตรวจตามได้ในโค้ด */
function Why({ pair }: { pair: PairDetail }) {
  const found = pair.signals
  if (!pair.level) return null
  const [first, second] = [nameOf(pair.first), nameOf(pair.second)]
  return (
    <section className="panel why mb-4">
      <h2>ทำไมจึงอยู่ระดับนี้</h2>
      <div className="why-grid">
        <ul className="reasons">{reasons(pair).map((text) => <li key={text}>{text}</li>)}</ul>
        {found && (
          <div className="meters">
            <Meter label="คำสั่งที่เหมือนกันเมื่อไม่ดูชื่อ" text={`${Math.round(found.statements)}%`} value={found.statements} />
            <Meter label="โครงสร้างหลังตัดพื้นฐานร่วม" text={found.adjusted === null ? 'ไม่มีผล' : `${Math.round(found.adjusted)}%`} value={found.adjusted ?? 0} />
            <Meter label="ลำดับการทำงานและการเรียกใช้" text={`${Math.round(found.flow)}%`} value={found.flow} />
          </div>
        )}
      </div>
      {found && (found.functions.length > 0 || found.names.length > 0 || found.comments.length > 0) && (
        <details>
          <summary>ดูฟังก์ชัน ชื่อ และคอมเมนต์ที่ตรงกัน</summary>
          {found.functions.length > 0 && (
            <div className="sheet scroll">
              <table className="rows">
                <thead><tr><th scope="col">ฟังก์ชันของ {first}</th><th scope="col">ฟังก์ชันของ {second}</th><th scope="col">เนื้อในเหมือนกัน</th></tr></thead>
                <tbody>{found.functions.map((row) => <tr key={`${row.first}/${row.first_line}`}><td data-label={first}><code>{row.first}</code><small>บรรทัด {row.first_line}</small></td><td data-label={second}><code>{row.second}</code><small>บรรทัด {row.second_line}</small></td><td data-label="เนื้อในเหมือนกัน">{row.percent}%</td></tr>)}</tbody>
              </table>
            </div>
          )}
          {found.names.length > 0 && <p><b>ชื่อที่ตรงกัน</b> {found.names.map((name) => <code key={name}>{name}</code>)}</p>}
          {found.comments.length > 0 && <div><b>คอมเมนต์ที่ตรงกัน</b><ul>{found.comments.map((text) => <li key={text}>{text}</li>)}</ul></div>}
        </details>
      )}
      <p className="form-text mb-0">ลำดับการทำงานใช้ประกอบเท่านั้น เพราะโปรแกรมที่เขียนแยกกันก็คล้ายกันได้มาก{found && ` ส่วนที่ระบายสีด้านล่างคือ${SHOWN[found.shown]}`}</p>
    </section>
  )
}

function Compare({ pair }: { pair: PairDetail }) {
  const matches = useMemo(() => {
    const order = pair.first.files.map((file) => file.id)
    return [...pair.matches].sort((a, b) => order.indexOf(a.first_file) - order.indexOf(b.first_file) || a.first_start - b.first_start)
  }, [pair])
  const [files, setFiles] = useState({
    first: matches[0]?.first_file ?? pair.first.files[0]?.id,
    second: matches[0]?.second_file ?? pair.second.files[0]?.id,
  })
  const [current, setCurrent] = useState(0)
  const [targets, setTargets] = useState<Partial<Record<Which, { line: number }>>>({})
  const [shown, setShown] = useState<Which>('first')
  const [synced, setSynced] = useState(true)
  const [follow, setFollow] = useState<Partial<Record<Which, { line: number }>>>({})

  const blocks = useMemo(() => {
    const of = (side: Which): Block[] => matches.flatMap((match, index) => match[`${side}_file`] === files[side]
      ? [{ id: index + 1, start: match[`${side}_start`], end: match[`${side}_end`] }] : [])
    return { first: of('first'), second: of('second') }
  }, [matches, files])

  /** from คือฝั่งที่กด อีกฝั่งจะเลื่อนไปหาส่วนเดียวกัน */
  function open(id: number, from?: Which, line = 0) {
    const match = matches[id - 1]
    setFiles({ first: match.first_file, second: match.second_file })
    setCurrent(id)
    setFollow({})
    setTargets({
      first: from === 'first' ? undefined : { line: from ? across(match, 'second', line) : match.first_start },
      second: from === 'second' ? undefined : { line: from ? across(match, 'first', line) : match.second_start },
    })
    if (from) setShown(other(from))
  }

  function scrolled(side: Which, line: number) {
    if (synced) setFollow({ [other(side)]: { line: partnerLine(line, blocks[side], blocks[other(side)]) } })
  }

  const step = (by: number) => open(current === 0 ? (by > 0 ? 1 : matches.length) : ((current - 1 + by + matches.length) % matches.length) + 1)
  return (
    <section aria-label="โค้ดของทั้งสองคน">
      <div className="compare-bar">
        {matches.length > 0 ? (
          <div className="buttons">
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => step(-1)}>ส่วนก่อนหน้า</button>
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => step(1)}>ส่วนถัดไป</button>
            <span role="status">{current ? `ส่วนที่ ${current} จาก ${matches.length}` : `ตรงกัน ${matches.length} ส่วน`}</span>
          </div>
        ) : <span>ไม่มีส่วนที่ตรงกันยาวพอ</span>}
        <label className="form-check mb-0 sync"><input type="checkbox" className="form-check-input" checked={synced} onChange={(event) => { setSynced(event.target.checked); setFollow({}) }} /> เลื่อนพร้อมกัน</label>
        <div className="tabs sides" role="group" aria-label="เลือกฝั่งที่แสดง">
          {(['first', 'second'] as const).map((side) => <button key={side} type="button" aria-pressed={shown === side} onClick={() => setShown(side)}>{shown === side && <i className="tab-line" aria-hidden="true" />}<span>{nameOf(pair[side])}</span></button>)}
        </div>
      </div>
      <div className={`compare show-${shown}`}>
        {(['first', 'second'] as const).map((side) => (
          <Pane
            key={side}
            side={pair[side]}
            language={pair.run.language}
            fileId={files[side]}
            onFile={(id) => { setFiles({ ...files, [side]: id }); setCurrent(0) }}
            blocks={blocks[side]}
            current={current}
            onBlock={(id, line) => open(id, side, line)}
            target={targets[side]}
            follow={follow[side]}
            onScrollLine={(line) => scrolled(side, line)}
          />
        ))}
      </div>
    </section>
  )
}

interface PaneProps {
  side: Side
  language: PairDetail['run']['language']
  fileId: number
  onFile: (id: number) => void
  blocks: Block[]
  current: number
  onBlock: (id: number, line: number) => void
  target?: { line: number }
  follow?: { line: number }
  onScrollLine: (line: number) => void
}

function Pane({ side, language, fileId, onFile, blocks, ...view }: PaneProps) {
  const file = side.files.find((item) => item.id === fileId)
  const name = nameOf(side)
  return (
    <div className="pane">
      <div className="pane-head">
        <h2>{side.submission_id ? <Link to={`/submissions/${side.submission_id}`}>{name}</Link> : name}</h2>
        <p>{side.section_name && `กลุ่ม ${side.section_name} `}ครั้งที่ {side.attempt} ส่ง {dateTime(side.submitted_at)}{!side.student && ' ไม่แสดงชื่อเพราะอยู่นอกกลุ่มที่คุณสอน'}</p>
      </div>
      {side.files.length > 1 && (
        <div className="file-tabs" role="group" aria-label={`ไฟล์ของ ${name}`}>
          {side.files.map((item) => <button key={item.id} type="button" aria-pressed={item.id === fileId} onClick={() => onFile(item.id)}>{item.path}</button>)}
        </div>
      )}
      {file && (
        <div className="code-box">
          <div className="bar"><span>{file.path}</span></div>
          <Code key={file.id} label={`โค้ดของ ${name} ไฟล์ ${file.path}`} value={file.content} language={language} blocks={blocks} {...view} />
        </div>
      )}
    </div>
  )
}

const CHOICES = [['new', 'ยังไม่พิจารณา'], ['cleared', 'ดูแล้ว ไม่มีข้อสังเกต'], ['suspected', 'ควรคุยเพิ่มเติม']] as const

function Decision({ pair, reload }: { pair: PairDetail; reload: () => void }) {
  const [busy, setBusy] = useState(false)
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    try {
      await api(`/similarity/pairs/${pair.id}/review`, { method: 'PUT', body: values })
      toast('บันทึกผลการพิจารณาแล้ว')
      reload()
    } catch (problem) {
      toast(errorText(problem), 'error')
    }
    setBusy(false)
  }
  return (
    <form className="panel mt-4 reading" onSubmit={save}>
      <h2>ผลการพิจารณา</h2>
      <fieldset>
        <legend className="visually-hidden">ผลการพิจารณา</legend>
        <div className="choices">
          {CHOICES.map(([value, label]) => <label key={value}><input type="radio" name="review" value={value} defaultChecked={pair.review === value} />{label}</label>)}
        </div>
      </fieldset>
      <Area label="บันทึก" help="อาจารย์ที่เห็นคู่นี้และผู้ดูแลระบบอ่านได้ นักศึกษาไม่เห็น" name="note" rows={3} maxLength={2000} defaultValue={pair.note} />
      <div className="buttons">
        <button type="submit" className="btn btn-primary" disabled={busy}>บันทึกผลการพิจารณา</button>
        {pair.reviewed_by && pair.reviewed_at && <span className="form-text">ล่าสุดโดย {pair.reviewed_by.full_name} {dateTime(pair.reviewed_at)}</span>}
      </div>
    </form>
  )
}
