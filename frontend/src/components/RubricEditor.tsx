import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, errorText, type Assignment, type Language } from '../api'
import { useUser } from '../auth'
import { points } from '../judging'
import { fileSize, LANGUAGES } from '../languages'
import { COMPONENT_KEYS, COMPONENTS, DEFAULT_RUBRIC, ELEMENTS, rubricProblem, weightSum, type ElementKind, type Example, type Preview, type Reference, type Rubric, type RubricData, type RubricElement } from '../rubric'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'
import { JudgeOffline } from './CheckView'
import { OpenRow } from './OpenRow'
import { WeightBar } from './Charts'
import { Field, Select } from './Field'
import { FormDialog } from './FormDialog'
import { Code } from './LazyCode'
import { SourceInput } from './SourceInput'
import { ErrorState, Loading } from './States'

const EXAMPLES: Record<Example['name'], string> = {
  perfect: 'ผ่านทุกชุด ส่งตรงเวลา',
  late: 'ผ่านทุกชุด แต่ส่งช้า',
  half: 'ผ่านครึ่งหนึ่ง โครงสร้างถูก 70%',
  broken: 'คอมไพล์ไม่ผ่าน โครงสร้างถูก 60%',
  empty: 'ไฟล์เปล่า หรือไม่เกี่ยวกับโจทย์',
}

interface Props {
  assignment: Assignment
  next: ReactNode
  onSaved: () => void
}

export function RubricEditor({ assignment, next, onSaved }: Props) {
  const path = `/assignments/${assignment.id}`
  const { data, error, status, retry, reload } = useApi<RubricData>(`${path}/rubric`)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading lines={8} />
  return <Editor key={data.version} assignment={assignment} data={data} next={next} reload={reload} onSaved={onSaved} />
}

function Editor({ assignment, data, next, reload, onSaved }: Props & { data: RubricData; reload: () => void }) {
  const path = `/assignments/${assignment.id}`
  const [rubric, setRubric] = useState<Rubric | null>(data.rubric)
  const [last, setLast] = useState<Rubric>(data.rubric ?? DEFAULT_RUBRIC) // สลับแบบไปมาแล้วค่าที่กรอกไว้ไม่หาย
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const problem = rubric && rubricProblem(rubric)
  const changed = JSON.stringify(rubric) !== JSON.stringify(data.rubric)

  const change = (part: Partial<Rubric>) => {
    const made = { ...last, ...part }
    setRubric(made)
    setLast(made)
    setError(undefined)
  }

  async function save() {
    if (problem) {
      setError(problem)
      return
    }
    setBusy(true)
    try {
      await api(`${path}/rubric`, { method: 'PUT', body: { rubric } })
      toast('บันทึกเกณฑ์คะแนนแล้ว')
      reload()
      onSaved()
    } catch (failure) {
      setError(errorText(failure))
    }
    setBusy(false)
  }

  return (
    <>
      <section className="panel" data-aos="fade-up">
        <fieldset className="mb-0">
          <legend><h2>วิธีคิดคะแนน</h2></legend>
          <div className="options">
            <label>
              <input type="radio" name="mode" checked={!rubric} onChange={() => { setRubric(null); setError(undefined) }} />
              <span><b>จากชุดทดสอบอย่างเดียว</b>คะแนนเท่ากับน้ำหนักของชุดที่ผ่าน โค้ดที่คอมไพล์ไม่ผ่านได้ 0</span>
            </label>
            <label>
              <input type="radio" name="mode" checked={!!rubric} onChange={() => change({})} />
              <span><b>แยกเกณฑ์</b>ให้คะแนนบางส่วนกับโค้ดที่ยังไม่เสร็จแต่มาถูกทาง และบอกเหตุผลทุกคะแนนที่หัก</span>
            </label>
          </div>
        </fieldset>
      </section>
      {rubric && (
        <div className="edit-grid mt-4">
          <div>
            <section className="panel" data-aos="fade-up">
              <h2>น้ำหนักของแต่ละด้าน</h2>
              <WeightBar weights={rubric.weights} />
              <div className="weights mt-4">
                {COMPONENT_KEYS.map((key) => (
                  <Field key={key} label={`${COMPONENTS[key].name} (%)`} help={COMPONENTS[key].help} type="number" min={0} max={100} value={Number.isNaN(rubric.weights[key]) ? '' : rubric.weights[key]} onChange={(event) => change({ weights: { ...rubric.weights, [key]: event.target.valueAsNumber } })} />
                ))}
              </div>
              <p className={weightSum(rubric) === 100 ? 'form-text' : 'form-text problem'} role="status">รวม {weightSum(rubric) || 0} จาก 100</p>
              <Field label="เพดานคะแนนเมื่อคอมไพล์ไม่ผ่าน (% ของคะแนนเต็ม)" type="number" min={0} max={100} value={Number.isNaN(rubric.failed_cap) ? '' : rubric.failed_cap} onChange={(event) => change({ failed_cap: event.target.valueAsNumber })} />
            </section>
            <Elements items={rubric.elements} onChange={(elements) => change({ elements })} />
          </div>
          <Examples path={path} rubric={problem ? null : rubric} max={assignment.max_score} />
        </div>
      )}
      {rubric && <References assignment={assignment} data={data} reload={reload} />}
      {rubric && assignment.submitted_count > 0 && <Effect path={path} rubric={rubric} problem={problem} max={assignment.max_score} />}
      {error && <div className="alert alert-danger mt-4" role="alert">{error}</div>}
      <div className="buttons mt-4 save-bar">
        <button type="button" className={changed ? 'btn btn-primary' : 'btn btn-quiet'} disabled={busy || !changed} onClick={save}>บันทึกเกณฑ์</button>
        {!changed && next}
        {changed && <p className="mb-0">มีการแก้ไขที่ยังไม่ได้บันทึก</p>}
      </div>
    </>
  )
}

function Elements({ items, onChange }: { items: RubricElement[]; onChange: (items: RubricElement[]) => void }) {
  const set = (index: number, part: Partial<RubricElement>) => onChange(items.map((item, at) => (at === index ? { ...item, ...part } : item)))
  return (
    <section className="panel" data-aos="fade-up">
      <h2>ส่วนที่โค้ดต้องมี</h2>
      <p>ไม่บังคับ ใช้คิดคะแนนโครงสร้าง และหักคะแนนเพิ่มได้เมื่อขาด โค้ดที่ไม่มีทางทำงานและฟังก์ชันที่ไม่ถูกเรียกจะไม่นับ</p>
      {items.map((item, index) => {
        const { needs } = ELEMENTS[item.kind]
        return (
          <fieldset className="element" key={index}>
            <legend className="visually-hidden">ข้อกำหนดที่ {index + 1}</legend>
            <Select label="ชนิด" value={item.kind} onChange={(event) => {
              const kind = event.target.value as ElementKind
              set(index, { kind, name: ELEMENTS[kind].needs ? item.name : '', deduct: kind === 'no_call' && !item.deduct ? 10 : item.deduct })
            }}>
              {(Object.keys(ELEMENTS) as ElementKind[]).map((kind) => <option key={kind} value={kind}>{ELEMENTS[kind].name}</option>)}
            </Select>
            <Field label={needs === 'optional' ? 'ชื่อ (ไม่บังคับ)' : 'ชื่อ'} value={item.name} maxLength={80} disabled={!needs} placeholder={needs ? undefined : 'ไม่ต้องระบุ'} spellCheck={false} onChange={(event) => set(index, { name: event.target.value.trim() })} />
            <Field label={item.kind === 'no_call' ? 'หักเมื่อใช้ (%)' : 'หักเมื่อขาด (%)'} type="number" min={0} max={100} value={Number.isNaN(item.deduct) ? '' : item.deduct} onChange={(event) => set(index, { deduct: event.target.valueAsNumber })} />
            <label className="tick"><input type="checkbox" checked={item.hidden} onChange={(event) => set(index, { hidden: event.target.checked })} />ไม่เปิดเผยต่อนักศึกษา</label>
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => onChange(items.filter((_, at) => at !== index))}>เอาออก<span className="visually-hidden">ข้อกำหนดที่ {index + 1}</span></button>
          </fieldset>
        )
      })}
      <button type="button" className="btn btn-quiet" disabled={items.length >= 20} onClick={() => onChange([...items, { kind: 'function', name: '', deduct: 0, hidden: false }])}><i className="bi bi-plus-lg" aria-hidden="true" />เพิ่มข้อกำหนด</button>
    </section>
  )
}

/** คำนวณโดยเซิร์ฟเวอร์ด้วยสูตรเดียวกับการตรวจจริง */
function Examples({ path, rubric, max }: { path: string; rubric: Rubric | null; max: number }) {
  const [items, setItems] = useState<Example[]>()
  const [failed, setFailed] = useState(false)
  const key = rubric && JSON.stringify(rubric)
  useEffect(() => {
    if (!key) return
    let current = true
    const timer = setTimeout(() => {
      api<Example[]>(`${path}/rubric/examples`, { method: 'POST', body: JSON.parse(key) }).then(
        (data) => { if (current) { setItems(data); setFailed(false) } },
        () => current && setFailed(true),
      )
    }, 300)
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [path, key])
  return (
    <section className="panel" data-aos="fade-up">
      <h2>ตัวอย่างคะแนนจากเกณฑ์นี้</h2>
      {!rubric ? <p className="problem mb-0">แก้เกณฑ์ให้ครบก่อน แล้วตัวอย่างจะแสดงที่นี่</p>
        : failed ? <p className="problem mb-0">คำนวณตัวอย่างไม่สำเร็จ ลองแก้เกณฑ์อีกครั้ง</p>
          : !items ? <Loading lines={4} /> : (
            <ul className="examples" aria-live="polite">
              {items.map((item) => <li key={item.name}><span>{EXAMPLES[item.name]}</span><b>{points(item.score)}</b><i style={{ width: `${(item.score * 100) / max}%` }} aria-hidden="true" /></li>)}
            </ul>
          )}
      <p className="form-text mb-0">จากคะแนนเต็ม {max}</p>
    </section>
  )
}

function References({ assignment, data, reload }: { assignment: Assignment; data: RubricData; reload: () => void }) {
  const user = useUser()
  const path = `/assignments/${assignment.id}/references`
  const draftKey = `oj:draft:${user.id}:reference-${assignment.id}`
  const [adding, setAdding] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string>()
  const [shown, setShown] = useState<Reference>()

  async function add(language: Language, files: File[]) {
    const body = new FormData()
    body.set('language', language)
    for (const file of files) body.append('files', file)
    setBusy(true)
    setProblem(undefined)
    try {
      await api(path, { method: 'POST', body })
      sessionStorage.removeItem(draftKey)
      toast('เพิ่มเฉลยอ้างอิงแล้ว')
      setAdding(false)
      reload()
    } catch (failure) {
      setProblem(errorText(failure))
    }
    setBusy(false)
  }

  const remove = (item: Reference) => confirm({
    title: 'ลบเฉลยอ้างอิงนี้?',
    text: `เฉลย ${LANGUAGES[item.language].name} วิธีที่ ${item.solution} จะไม่ถูกใช้ในการตรวจครั้งต่อไป คะแนนเดิมไม่เปลี่ยน`,
    action: 'ลบ',
    danger: true,
    run: async () => {
      await api(`${path}/${item.language}/${item.solution}`, { method: 'DELETE' })
      toast('ลบเฉลยอ้างอิงแล้ว')
      reload()
    },
  })

  return (
    <section className="panel" data-aos="fade-up">
      <div className="section-head">
        <h2>เฉลยอ้างอิง</h2>
        {!adding && <button type="button" className="btn btn-quiet btn-sm" onClick={() => setAdding(true)}><i className="bi bi-plus-lg" aria-hidden="true" />เพิ่มเฉลย</button>}
      </div>
      <p>ใช้เทียบโครงสร้างของโค้ดที่ยังไม่ผ่านทุกชุด นักศึกษาไม่เห็นเฉลย ถ้าโจทย์ทำได้หลายวิธี ให้เพิ่มวิธีละหนึ่งเฉลย ระบบใช้วิธีที่ใกล้ที่สุด</p>
      {data.missing_references.length > 0 && <p className="form-text">ยังไม่มีเฉลยของ {data.missing_references.map((item) => LANGUAGES[item].name).join(', ')} ภาษาเหล่านี้จะเทียบเฉพาะส่วนที่กำหนด ถ้าไม่ได้กำหนดไว้ น้ำหนักโครงสร้างจะเฉลี่ยไปด้านอื่น</p>}
      {data.references.length > 0 && (
        <ul className="files">
          {data.references.map((item) => (
            <li key={`${item.language} ${item.solution}`}>
              <span><b>{LANGUAGES[item.language].name} วิธีที่ {item.solution}</b><small>{item.files.map((file) => `${file.path} ${fileSize(file.size)}`).join(', ')}</small></span>
              <span className="buttons">
                <button type="button" className="btn btn-quiet btn-sm" onClick={() => setShown(item)}>ดูโค้ด<span className="visually-hidden">เฉลย {LANGUAGES[item.language].name} วิธีที่ {item.solution}</span></button>
                <button type="button" className="btn btn-quiet btn-sm" onClick={() => remove(item)}>ลบ<span className="visually-hidden">เฉลย {LANGUAGES[item.language].name} วิธีที่ {item.solution}</span></button>
              </span>
            </li>
          ))}
        </ul>
      )}
      {adding && (
        <div className="mt-4">
          {problem && <div className="alert alert-danger" role="alert">{problem}</div>}
          <SourceInput languages={assignment.allowed_languages} draftKey={draftKey} submitLabel="เพิ่มเฉลยนี้" secondary busy={busy} onReady={add} />
          <button type="button" className="btn btn-link mt-4" onClick={() => setAdding(false)}>ยกเลิก</button>
        </div>
      )}
      {shown && (
        <FormDialog title={`เฉลย ${LANGUAGES[shown.language].name} วิธีที่ ${shown.solution}`} submitLabel="ปิด" cancelLabel="ย้อนกลับ" wide onSubmit={async () => undefined} onClose={() => setShown(undefined)}>
          {shown.files.map((file) => <ReferenceFile key={file.id} path={`${path}/${file.id}`} name={file.path} language={shown.language} />)}
        </FormDialog>
      )}
    </section>
  )
}

function ReferenceFile({ path, name, language }: { path: string; name: string; language: Language }) {
  const { data, error, retry } = useApi<{ content: string }>(path)
  if (error) return <ErrorState message={error} onRetry={retry} />
  if (!data) return <Loading />
  return <div className="code-box mb-4"><div className="bar"><span>{name}</span></div><Code label={`โค้ดในไฟล์ ${name}`} value={data.content} language={language} /></div>
}

/** คะแนนที่จะเปลี่ยนถ้าใช้เกณฑ์นี้ ยังไม่แตะคะแนนจริง */
function Effect({ path, rubric, problem, max }: { path: string; rubric: Rubric; problem: string | null; max: number }) {
  const { data, error, retry, reload } = useApi<Preview | null>(`${path}/rubric/preview`)
  const waiting = data?.status === 'queued' || data?.status === 'running'
  usePoll(waiting, reload)
  const same = !!data && JSON.stringify(data.rubric) === JSON.stringify(rubric)
  const changes = data?.rows.filter((row) => row.before !== row.after) ?? []

  async function start() {
    try {
      await api(`${path}/rubric/preview`, { method: 'POST', body: rubric })
      reload()
    } catch (failure) {
      toast(errorText(failure), 'error')
    }
  }

  return (
    <section className="panel" data-aos="fade-up">
      <h2>ผลต่องานที่ส่งแล้ว</h2>
      <p>คำนวณคะแนนใหม่ให้ดูก่อน โดยไม่เปลี่ยนคะแนนจริง หลังบันทึกเกณฑ์แล้วคะแนนเดิมยังคงอยู่จนกว่าคุณจะกดตรวจซ้ำทั้งหมดในหน้างาน</p>
      <button type="button" className="btn btn-quiet" disabled={!!problem || waiting} onClick={start}>{waiting ? 'กำลังคำนวณ' : data ? 'คำนวณใหม่' : 'ดูผลก่อนใช้'}</button>
      {waiting && <div className="mt-4"><JudgeOffline /></div>}
      {error && <ErrorState message={error} onRetry={retry} />}
      {data?.status === 'failed' && <p className="problem mt-3 mb-0">คำนวณไม่สำเร็จ ลองใหม่อีกครั้ง</p>}
      {data?.status === 'done' && (
        <div className="mt-4">
          {!same && <div className="note warn mb-4"><p>ผลนี้มาจากเกณฑ์ก่อนแก้ครั้งล่าสุด กดคำนวณใหม่เพื่อดูเกณฑ์ปัจจุบัน</p></div>}
          <p role="status">{data.rows.length === 0 ? 'ยังไม่มีงานที่ตรวจเสร็จให้คำนวณ' : `คะแนนเปลี่ยน ${changes.length} จาก ${data.rows.length} คน`}</p>
          {data.rows.length > 0 && (
            <div className="sheet scroll">
              <table className="rows">
                <thead><tr><th scope="col">นักศึกษา</th><th scope="col">คะแนนตอนนี้</th><th scope="col">ตามเกณฑ์นี้</th><th scope="col">ต่างกัน</th></tr></thead>
                <tbody>
                  {data.rows.map((row) => {
                    const gap = row.after - (row.before ?? 0)
                    return (
                      <OpenRow key={row.submission_id} to={`/submissions/${row.submission_id}`}>
                        <td data-label="นักศึกษา"><Link to={`/submissions/${row.submission_id}`}>{row.student.full_name}</Link>{row.is_overridden && <small>อาจารย์แก้คะแนนไว้ คะแนนที่ใช้จริงจะไม่เปลี่ยน</small>}</td>
                        <td data-label="คะแนนตอนนี้">{row.before === null ? '-' : points(row.before)}</td>
                        <td data-label="ตามเกณฑ์นี้">{points(row.after)} จาก {max}</td>
                        <td data-label="ต่างกัน">{gap === 0 ? 'เท่าเดิม' : `${gap > 0 ? 'เพิ่ม' : 'ลด'} ${points(Math.abs(gap))}`}</td>
                      </OpenRow>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
