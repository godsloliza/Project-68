import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { toast } from '../alerts'
import { api, apiAll, apiFile, errorText, type ImportPreview, type Section } from '../api'
import { Badge } from '../components/Badge'
import { Select } from '../components/Field'
import { FileDrop } from '../components/FileDrop'
import { PageHeader } from '../components/PageHeader'
import { download } from '../download'
import { useApi } from '../useApi'

const MAX_BYTES = 256 * 1024
const CRUMBS = [{ to: '/users', label: 'ผู้ใช้' }]
const loadAll = (path: string) => apiAll<Section>(path)

export function ImportUsers() {
  const [params] = useSearchParams()
  const { data: sections, error: sectionsError } = useApi('/sections', loadAll)
  const [sectionId, setSectionId] = useState(params.get('section') ?? '')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<ImportPreview | null>(null)
  const [passwords, setPasswords] = useState<Blob | null>(null)
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function run(work: () => Promise<void>) {
    setBusy(true)
    setError(undefined)
    try {
      await work()
    } catch (problem) {
      setError(errorText(problem))
    } finally {
      setBusy(false)
    }
  }

  function choose(chosen: File | null) {
    setFile(chosen)
    setPreview(null)
    setError(undefined)
    if (!chosen) return
    if (chosen.size > MAX_BYTES) {
      setError('ไฟล์ใหญ่เกิน 256 KB')
      return
    }
    void run(async () => setPreview(await api('/users/import/preview', { method: 'POST', body: chosen })))
  }

  const save = () =>
    run(async () => {
      const query = sectionId ? `?section_id=${sectionId}` : ''
      const result = await apiFile(`/users/import${query}`, { method: 'POST', body: file })
      setPasswords(result)
      download(result, 'temporary-passwords.csv')
      toast('นำเข้านักศึกษาแล้ว')
    })

  if (passwords && preview) {
    return (
      <>
        <PageHeader title="นำเข้านักศึกษา" crumbs={CRUMBS} />
        <section className="panel" data-aos="fade-up">
          <h2>สร้างบัญชีแล้ว {preview.valid} คน</h2>
          <p>
            ไฟล์ temporary-passwords.csv มีรหัสผ่านชั่วคราวของทุกคน ระบบไม่เก็บรหัสเหล่านี้ไว้
            เมื่อออกจากหน้านี้แล้วจะดาวน์โหลดอีกไม่ได้ กรุณาลบไฟล์หลังแจกรหัสครบ
          </p>
          <div className="buttons">
            <button type="button" className="btn btn-primary" onClick={() => download(passwords, 'temporary-passwords.csv')}>ดาวน์โหลดอีกครั้ง</button>
            <Link className="btn btn-quiet" to={sectionId ? `/sections/${sectionId}` : '/users'}>เสร็จสิ้น</Link>
          </div>
        </section>
      </>
    )
  }

  return (
    <>
      <PageHeader title="นำเข้านักศึกษา" crumbs={CRUMBS} description="สร้างบัญชีนักศึกษาหลายคนพร้อมกัน ระบบตรวจทุกแถวให้ดูก่อน และยังไม่บันทึกจนกว่าจะกดสร้างบัญชี" />
      <div className="split">
      <section className="panel" data-aos="fade-up">
        <p>
          ใช้ไฟล์ CSV แบบ UTF-8 ที่มีคอลัมน์ email, full_name และ student_code (เว้นว่างได้) ไม่เกิน 300 คนต่อไฟล์{' '}
          <button
            type="button"
            className="btn btn-link p-0 align-baseline"
            onClick={() => run(async () => download(await apiFile('/users/import/template'), 'students-template.csv'))}
          >
            ดาวน์โหลดไฟล์ตัวอย่าง
          </button>
        </p>
        <div className="mt-3">
          <FileDrop label="ไฟล์ CSV" help={file ? `ไฟล์ที่เลือก: ${file.name}` : 'ยังไม่ได้เลือกไฟล์'} accept=".csv,text/csv" disabled={busy} onFiles={(files) => choose(files[0] ?? null)} />
          <div className="mt-3">
          <Select label="เพิ่มเข้ากลุ่มเรียน" value={sectionId} disabled={busy} onChange={(event) => setSectionId(event.target.value)}>
            <option value="">ไม่เพิ่มเข้ากลุ่ม</option>
            {sections?.filter((s) => !s.is_closed && !s.course_closed).map((s) => (
              <option key={s.id} value={s.id}>{s.course_code} กลุ่ม {s.name} ภาคเรียน {s.term}</option>
            ))}
          </Select>
          </div>
        </div>
        {sectionsError && <p className="problem" role="alert">โหลดกลุ่มเรียนไม่ได้: {sectionsError}</p>}
        {error && <div className="alert alert-danger mb-0" role="alert">{error}</div>}
      </section>
      <section className="panel" data-aos="fade-up">
        <h2>หน้าตาของไฟล์</h2>
        <pre className="csv">{'email,full_name,student_code\nsomchai@example.com,สมชาย ใจดี,650101\nsuda@example.com,สุดา ตั้งใจ,'}</pre>
        <p className="form-text mb-0">แถวแรกเป็นชื่อคอลัมน์ แถวที่ไม่มีรหัสนักศึกษาให้เว้นหลังจุลภาคตัวสุดท้าย</p>
      </section>
      </div>
      {preview && (
        <section className="block mt-4" data-aos="fade-up">
          <h2 className="mb-3">ตรวจแล้ว {preview.rows.length} แถว: ถูกต้อง {preview.valid} ไม่ถูกต้อง {preview.invalid}</h2>
          {preview.invalid > 0 && <p>ยังไม่มีการบันทึกข้อมูล แก้แถวที่ไม่ถูกต้องในไฟล์ แล้วเลือกไฟล์อีกครั้ง</p>}
          <div className="sheet"><table className="rows">
            <thead>
              <tr>
                <th scope="col">บรรทัด</th>
                <th scope="col">อีเมล</th>
                <th scope="col">ชื่อ</th>
                <th scope="col">รหัสนักศึกษา</th>
                <th scope="col">ผลตรวจ</th>
              </tr>
            </thead>
            <tbody>
              {preview.rows.map((row) => (
                <tr key={row.line}>
                  <td data-label="บรรทัด">{row.line}</td>
                  <td data-label="อีเมล">{row.email || '-'}</td>
                  <td data-label="ชื่อ">{row.full_name || '-'}</td>
                  <td data-label="รหัสนักศึกษา">{row.student_code ?? '-'}</td>
                  <td data-label="ผลตรวจ">
                    {row.errors.length === 0 ? <Badge tone="good" icon="bi-check-circle">ถูกต้อง</Badge> : <span className="problem"><i className="bi bi-x-circle" aria-hidden="true" /> {row.errors.join(', ')}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
          <button type="button" className="btn btn-primary mt-3" disabled={busy || preview.invalid > 0} onClick={save}>
            {busy ? 'กำลังสร้างบัญชี' : `สร้างบัญชี ${preview.valid} คน`}
          </button>
        </section>
      )}
    </>
  )
}
