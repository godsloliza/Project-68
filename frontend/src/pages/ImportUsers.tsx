import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { api, apiAll, apiFile, errorText, type ImportPreview, type Section } from '../api'
import { Field, Select } from '../components/Field'
import { download } from '../download'
import { useToast } from '../toast'
import { useApi } from '../useApi'

const MAX_BYTES = 256 * 1024
const loadAll = (path: string) => apiAll<Section>(path)

export function ImportUsers() {
  const toast = useToast()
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
        <h1>นำเข้านักศึกษา</h1>
        <section className="panel">
          <h2>สร้างบัญชีแล้ว {preview.valid} คน</h2>
          <p>
            ไฟล์ temporary-passwords.csv มีรหัสผ่านชั่วคราวของทุกคน ระบบไม่เก็บรหัสเหล่านี้ไว้
            เมื่อออกจากหน้านี้แล้วจะดาวน์โหลดอีกไม่ได้ กรุณาลบไฟล์หลังแจกรหัสครบ
          </p>
          <div className="buttons">
            <button type="button" className="btn btn-primary" onClick={() => download(passwords, 'temporary-passwords.csv')}>ดาวน์โหลดอีกครั้ง</button>
            <Link className="btn btn-outline-primary" to={sectionId ? `/sections/${sectionId}` : '/users'}>เสร็จสิ้น</Link>
          </div>
        </section>
      </>
    )
  }

  return (
    <>
      <p className="crumb"><Link to="/users">ผู้ใช้</Link></p>
      <h1>นำเข้านักศึกษา</h1>
      <section className="panel mb-4">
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
        <div className="forms">
          <Field label="ไฟล์ CSV" type="file" accept=".csv,text/csv" disabled={busy} onChange={(event) => choose(event.target.files?.[0] ?? null)} />
          <Select label="เพิ่มเข้ากลุ่มเรียน" value={sectionId} disabled={busy} onChange={(event) => setSectionId(event.target.value)}>
            <option value="">ไม่เพิ่มเข้ากลุ่ม</option>
            {sections?.filter((s) => !s.is_closed && !s.course_closed).map((s) => (
              <option key={s.id} value={s.id}>{s.course_code} กลุ่ม {s.name} ภาคเรียน {s.term}</option>
            ))}
          </Select>
        </div>
        {sectionsError && <p className="text-danger" role="alert">โหลดกลุ่มเรียนไม่ได้: {sectionsError}</p>}
        {error && <div className="alert alert-danger mb-0" role="alert">{error}</div>}
      </section>
      {preview && (
        <section className="panel">
          <h2>ตรวจแล้ว {preview.rows.length} แถว: ถูกต้อง {preview.valid} ไม่ถูกต้อง {preview.invalid}</h2>
          {preview.invalid > 0 && <p>ยังไม่มีการบันทึกข้อมูล แก้แถวที่มีข้อความสีแดงในไฟล์ แล้วเลือกไฟล์อีกครั้ง</p>}
          <table className="table rows">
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
                    {row.errors.length === 0 ? 'ถูกต้อง' : <span className="text-danger">{row.errors.join(', ')}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button type="button" className="btn btn-primary mt-3" disabled={busy || preview.invalid > 0} onClick={save}>
            {busy ? 'กำลังสร้างบัญชี' : `สร้างบัญชี ${preview.valid} คน`}
          </button>
        </section>
      )}
    </>
  )
}
