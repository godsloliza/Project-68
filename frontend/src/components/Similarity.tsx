import { useState } from 'react'
import { Link } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, ApiError, type Language } from '../api'
import { fileSize, LANGUAGES } from '../languages'
import { active, LEVELS, NOTHING_FOUND, RUN_ERRORS, type Level, type Overview, type Run } from '../similarity'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'
import { Badge } from './Badge'
import { OpenRow } from './OpenRow'
import { JudgeOffline } from './CheckView'
import { FileDrop } from './FileDrop'
import { FormDialog } from './FormDialog'
import { EmptyState, ErrorState, Loading } from './States'

export function RunBadge({ run }: { run: Run }) {
  if (run.status === 'failed') return <Badge tone="warn" icon="bi-tools">ไม่สำเร็จ</Badge>
  if (run.status === 'queued') return <Badge tone="wait" icon="bi-hourglass">รอวิเคราะห์</Badge>
  if (run.status === 'running') return <Badge tone="wait" icon="bi-arrow-repeat">กำลังวิเคราะห์</Badge>
  return run.outdated ? <Badge tone="warn" icon="bi-clock-history">ควรวิเคราะห์ใหม่</Badge> : <Badge tone="good" icon="bi-check-circle">ล่าสุด</Badge>
}

export function LevelBadge({ level }: { level: Level | null }) {
  if (level === null) return <Badge icon="bi-question-circle">ยังไม่จัดระดับ</Badge>
  const { name, tone, icon } = LEVELS[level]
  return <Badge tone={tone} icon={icon}>{name}</Badge>
}

export const SignalNote = () => (
  <div className="note mb-4"><p>ความคล้ายเป็นข้อมูลประกอบ ไม่ใช่ข้อสรุป โค้ดอาจคล้ายกันเพราะโจทย์บังคับหรือเรียนมาด้วยกัน ผลนี้ไม่มีผลต่อคะแนน และนักศึกษาไม่เห็น</p></div>
)

/** แท็บความคล้ายของงานหนึ่ง: เริ่มวิเคราะห์ โค้ดตั้งต้น และผลที่ผ่านมา */
export function Similarity({ assignmentId }: { assignmentId: number }) {
  const path = `/assignments/${assignmentId}`
  const { data, error, status, retry, reload } = useApi<Overview>(`${path}/similarity`)
  const [editing, setEditing] = useState<Language | null>(null)
  const [busy, setBusy] = useState(false)
  const waiting = !!data?.runs.some(active)
  usePoll(waiting, reload)
  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!data) return <Loading />

  async function start(language: Language) {
    setBusy(true)
    try {
      await api(`${path}/similarity`, { method: 'POST', body: { language } })
      toast(`เริ่มวิเคราะห์โค้ด ${LANGUAGES[language].name} แล้ว`)
    } catch (problem) {
      toast(problem instanceof ApiError ? problem.message : 'เริ่มวิเคราะห์ไม่สำเร็จ', 'error')
    }
    setBusy(false)
    reload()
  }

  const remove = (language: Language) => confirm({
    title: 'ลบโค้ดตั้งต้น?',
    text: `การวิเคราะห์ ${LANGUAGES[language].name} ครั้งต่อไปจะนับโค้ดส่วนนี้เป็นส่วนที่คล้ายกัน`,
    action: 'ลบ',
    danger: true,
    run: async () => {
      await api(`${path}/base-code/${language}`, { method: 'DELETE' })
      toast('ลบโค้ดตั้งต้นแล้ว')
      reload()
    },
  })

  return (
    <>
      <SignalNote />
      {waiting && <JudgeOffline />}
      <div className="review-grid">
        {data.languages.map(({ language, submissions, base_files: base }) => {
          const running = data.runs.find((run) => run.language === language && active(run))
          const name = LANGUAGES[language].name
          return (
            <section className="panel" key={language}>
              <h2>{name}</h2>
              <dl className="facts">
                <dt>ผู้ส่ง</dt><dd>{submissions} คน นับครั้งล่าสุดทุกกลุ่มเรียน</dd>
                <dt>โค้ดตั้งต้น</dt>
                <dd>{base.length === 0 ? 'ไม่มี' : base.map((file) => <span className="d-block" key={file.id}>{file.path} <small>{fileSize(file.size)}</small></span>)}</dd>
              </dl>
              <div className="buttons mt-4">
                <button type="button" className="btn btn-primary" disabled={busy || submissions < 2 || !!running} onClick={() => start(language)}>
                  {running ? 'กำลังวิเคราะห์' : <>วิเคราะห์<span className="visually-hidden"> {name}</span></>}
                </button>
                {data.can_edit && <button type="button" className="btn btn-quiet" onClick={() => setEditing(language)}>{base.length ? 'เปลี่ยนโค้ดตั้งต้น' : 'เพิ่มโค้ดตั้งต้น'}<span className="visually-hidden"> {name}</span></button>}
                {data.can_edit && base.length > 0 && <button type="button" className="btn btn-link" onClick={() => remove(language)}>ลบ<span className="visually-hidden">โค้ดตั้งต้น {name}</span></button>}
              </div>
              {submissions < 2 && <p className="form-text mb-0">ต้องมีผู้ส่งอย่างน้อยสองคน</p>}
            </section>
          )
        })}
      </div>
      <section className="block">
        <h2 className="mb-3">ผลที่ผ่านมา</h2>
        {data.runs.length === 0 ? (
          <EmptyState art="compare" title="ยังไม่ได้วิเคราะห์">ระบบเริ่มเองหนึ่งครั้งหลังปิดรับครบทุกกลุ่ม หรือกดวิเคราะห์ได้ทุกเมื่อ</EmptyState>
        ) : (
          <ul className="ledger" data-aos="fade-up">
            {data.runs.map((run) => (
              <OpenRow as="li" key={run.id} to={run.status === 'done' ? `/similarity/${run.id}` : undefined}>
                <div className="gutter"><b>{LANGUAGES[run.language].name}</b><small>{run.status === 'done' ? `${run.submissions} คน` : ''}</small></div>
                <div className="line">
                  {run.status === 'done' ? <Link to={`/similarity/${run.id}`}>ผลวันที่ {dateTime(run.finished_at!)}</Link> : <span>{run.status === 'failed' ? `วิเคราะห์ไม่สำเร็จ ${dateTime(run.finished_at!)}` : `เริ่มเมื่อ ${dateTime(run.created_at)}`}</span>}
                  <small>
                    <span>{run.automatic ? 'ระบบเริ่มเองหลังปิดรับ' : `เริ่มโดย ${run.created_by?.full_name}`}</span>
                    {run.notable !== null && <span>{run.notable ? `ควรเปิดดู ${run.notable} คู่` : NOTHING_FOUND}</span>}
                    {run.error && <span className="problem">{RUN_ERRORS[run.error] ?? RUN_ERRORS.system}</span>}
                  </small>
                </div>
                <div className="end"><RunBadge run={run} /></div>
              </OpenRow>
            ))}
          </ul>
        )}
      </section>
      {editing && <BaseCode path={path} language={editing} onClose={() => setEditing(null)} onSaved={reload} />}
    </>
  )
}

function BaseCode({ path, language, onClose, onSaved }: { path: string; language: Language; onClose: () => void; onSaved: () => void }) {
  const [files, setFiles] = useState<File[]>([])
  const { name, code, headers } = LANGUAGES[language]

  async function save() {
    if (files.length === 0) throw new ApiError(0, 'เลือกไฟล์ก่อนบันทึก')
    const body = new FormData()
    body.set('language', language)
    for (const file of files) body.append('files', file)
    await api(`${path}/base-code`, { method: 'POST', body })
    toast('บันทึกโค้ดตั้งต้นแล้ว')
    onSaved()
  }

  return (
    <FormDialog title={`โค้ดตั้งต้น ${name}`} submitLabel="บันทึก" onSubmit={save} onClose={onClose}>
      <p>โค้ดที่แจกให้ทุกคน จะไม่นับเป็นส่วนที่คล้ายกัน ไฟล์ชุดใหม่แทนที่ชุดเดิมทั้งหมด</p>
      <FileDrop label="ไฟล์โค้ดตั้งต้น" multiple accept={[...code, ...headers, '.zip'].join(',')} help={`ไฟล์ ${[...code, ...headers].join(' ')} หรือ ZIP หนึ่งไฟล์`} onFiles={setFiles} />
      {files.length > 0 && (
        <ul className="file-list" aria-label="ไฟล์ที่เลือก">
          {files.map((file) => <li key={file.name}><span className="name">{file.name}</span><span className="size">{fileSize(file.size)}</span></li>)}
        </ul>
      )}
    </FormDialog>
  )
}
