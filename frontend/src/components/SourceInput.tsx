import { AnimatePresence } from 'motion/react'
import * as m from 'motion/react-m'
import { useState } from 'react'
import type { Judge, Language } from '../api'
import { extension, EXTRAS, fileSize, languageOf, LANGUAGES } from '../languages'
import { useApi } from '../useApi'
import { FileDrop } from './FileDrop'
import { Code } from './LazyCode'
import { TabLine } from './Motion'

const MAX_UPLOAD = 10 * 1024 * 1024
const MAX_FILES = 100

/** ตรวจเบื้องต้นให้รู้ผลทันที เซิร์ฟเวอร์ตรวจซ้ำทั้งหมด */
function check(files: File[], language: Language): string | null {
  if (files.length === 0) return 'เลือกไฟล์หรือเขียนโค้ดก่อนส่ง'
  if (files.length > MAX_FILES) return `ส่งได้ไม่เกิน ${MAX_FILES} ไฟล์`
  if (files.reduce((sum, file) => sum + file.size, 0) > MAX_UPLOAD) return 'ไฟล์รวมกันใหญ่เกิน 10 MB'
  const zips = files.filter((file) => extension(file.name) === '.zip')
  if (zips.length > 0) return files.length > 1 ? 'ส่ง ZIP ได้ครั้งละหนึ่งไฟล์ และห้ามปนกับไฟล์อื่น' : null
  const { name, code, headers } = LANGUAGES[language]
  const wrong = files.find((file) => ![...code, ...headers, ...EXTRAS].includes(extension(file.name)))
  if (wrong) return `${wrong.name} ไม่ใช่ไฟล์ของภาษา ${name}`
  return files.some((file) => code.includes(extension(file.name))) ? null : `ไม่พบไฟล์โค้ดภาษา ${name}`
}

interface Props {
  languages: Language[]
  /** เก็บโค้ดที่เขียนค้างไว้เฉพาะในแท็บนี้ ผู้เรียกล้างเมื่อส่งแล้ว */
  draftKey: string
  submitLabel: string
  busy?: boolean
  /** หน้านั้นมีปุ่มหลักอื่นอยู่แล้ว */
  secondary?: boolean
  onReady: (language: Language, files: File[]) => void
}

/** เลือกภาษา แล้วอัปโหลดไฟล์หรือเขียนโค้ด ใช้ทั้งหน้าส่งงานและการทดลองรันของผู้สอน */
export function SourceInput({ languages, draftKey, submitLabel, busy, secondary, onReady }: Props) {
  const judge = useApi<Judge>('/judge')
  const [language, setLanguage] = useState<Language>(languages[0])
  const [writing, setWriting] = useState(() => sessionStorage.getItem(draftKey) !== null)
  const [code, setCode] = useState(() => sessionStorage.getItem(draftKey) ?? '')
  const [files, setFiles] = useState<File[]>([])
  const [error, setError] = useState<string | null>(null)
  const chosen = LANGUAGES[language]
  const info = judge.data?.languages.find((item) => item.language === language)
  const sending = writing ? (code.trim() ? [new File([code], chosen.main)] : []) : files

  function add(added: File[]) {
    // ไฟล์ชื่อเดิมแทนที่ไฟล์เก่า
    const names = new Set(added.map((file) => file.name))
    setFiles([...files.filter((file) => !names.has(file.name)), ...added])
    setError(null)
    const found = added.map((file) => languageOf(file.name)).find(Boolean)
    if (found && languages.includes(found)) setLanguage(found)
  }

  return (
    <div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <fieldset>
        <legend>ภาษา</legend>
        <div className="choices">
          {languages.map((item) => (
            <label key={item}>
              <input type="radio" name="language" value={item} checked={language === item} onChange={() => { setLanguage(item); setError(null) }} />
              {LANGUAGES[item].name}
            </label>
          ))}
        </div>
        {info?.version && <p className="form-text">ตรวจด้วย {info.version}</p>}
        {info?.rule && <p className="form-text">{info.rule}</p>}
      </fieldset>
      <div className="tabs" role="group" aria-label="วิธีส่ง">
        <button type="button" aria-pressed={!writing} onClick={() => { setWriting(false); setError(null) }}>{!writing && <TabLine group="source" active="file" />}<i className="bi bi-upload" aria-hidden="true" /><span>อัปโหลดไฟล์</span></button>
        <button type="button" aria-pressed={writing} onClick={() => { setWriting(true); setError(null) }}>{writing && <TabLine group="source" active="code" />}<i className="bi bi-code-slash" aria-hidden="true" /><span>เขียนหรือวางโค้ด</span></button>
      </div>
      {writing ? (
        <>
          <div className="code-box">
            <div className="bar"><span>{chosen.main}</span></div>
            <Code
              label={`โค้ดภาษา ${chosen.name}`}
              language={language}
              value={code}
              onChange={(value) => {
                setCode(value)
                sessionStorage.setItem(draftKey, value)
              }}
            />
          </div>
          <p className="form-text">ใช้คีย์บอร์ด: กด Esc แล้วกด Tab เพื่อออกจากช่องโค้ด</p>
        </>
      ) : (
        <>
          <FileDrop
            label="ไฟล์โค้ด"
            multiple
            accept={[...chosen.code, ...chosen.headers, ...EXTRAS, '.zip'].join(',')}
            help={`ไฟล์ ${chosen.code.join(' ')} หลายไฟล์ หรือ ZIP หนึ่งไฟล์ รวมไม่เกิน 10 MB`}
            onFiles={add}
          />
          {files.length > 0 && (
            <ul className="file-list" aria-label="ไฟล์ที่จะส่ง">
              <AnimatePresence initial={false}>
              {files.map((file) => (
                <m.li key={file.name} className="arrive" exit={{ opacity: 0, x: 12 }} transition={{ duration: 0.15 }}>
                  <span className="name">{file.name}</span>
                  <span className="size">{fileSize(file.size)}</span>
                  <button type="button" className="btn btn-quiet btn-sm" aria-label={`เอา ${file.name} ออก`} onClick={() => setFiles(files.filter((other) => other !== file))}>เอาออก</button>
                </m.li>
              ))}
              </AnimatePresence>
            </ul>
          )}
        </>
      )}
      <button
        type="button"
        className={`btn ${secondary ? 'btn-quiet' : 'btn-primary'} mt-4`}
        disabled={busy}
        onClick={() => {
          const problem = check(sending, language)
          setError(problem)
          if (!problem) onReady(language, sending)
        }}
      >
        {submitLabel}
      </button>
    </div>
  )
}
