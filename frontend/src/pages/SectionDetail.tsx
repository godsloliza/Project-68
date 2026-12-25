import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, errorText, type Section, type Student } from '../api'
import { useUser } from '../auth'
import { StudentName } from '../components/Avatar'
import { ClosedBadge } from '../components/Badge'
import { SectionFields } from '../components/CourseFields'
import { Field } from '../components/Field'
import { FormDialog } from '../components/FormDialog'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { courseBody } from '../courseBody'
import { useApi } from '../useApi'
import { courseTitle } from '../course'

export function SectionDetail() {
  const { id } = useParams()
  const user = useUser()
  const path = `/sections/${id}`
  const { data: section, error, status, retry, reload } = useApi<Section>(path)
  const [search, setSearch] = useState('')
  const [version, setVersion] = useState(0)
  const [editing, setEditing] = useState(false)

  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
  if (!section) return <Loading />

  const closed = section.is_closed || section.course_closed
  const done = (text: string) => {
    toast(text)
    reload()
    setVersion((n) => n + 1)
  }
  const send = (text: string, url: string, method: string, body?: unknown) =>
    api(url, { method, body }).then(() => done(text))
  const askToggle = () => confirm({
    title: section.is_closed ? 'เปิดกลุ่มนี้?' : 'ปิดกลุ่มนี้?',
    text: section.is_closed ? 'กลุ่มนี้จะรับนักศึกษาเพิ่มได้อีกครั้ง' : 'กลุ่มนี้จะรับนักศึกษาเพิ่มไม่ได้ รายชื่อเดิมยังอยู่ครบ และเปิดกลับได้ภายหลัง',
    action: section.is_closed ? 'เปิดกลุ่ม' : 'ปิดกลุ่ม',
    danger: !section.is_closed,
    run: () => send(section.is_closed ? 'เปิดกลุ่มแล้ว' : 'ปิดกลุ่มแล้ว', `${path}/status`, 'PATCH', { is_closed: !section.is_closed }),
  })
  const askNewCode = () => confirm({
    title: section.join_code ? 'เปลี่ยนรหัสเข้าร่วม?' : 'เปิดใช้รหัสใหม่?',
    text: section.join_code ? 'รหัสเดิมจะใช้ไม่ได้ทันที นักศึกษาที่เข้าร่วมแล้วไม่ได้รับผลกระทบ' : 'นักศึกษาที่มีรหัสใหม่จะเข้าร่วมกลุ่มนี้ได้',
    action: 'สร้างรหัสใหม่',
    run: () => send('สร้างรหัสเข้าร่วมใหม่แล้ว', `${path}/join-code`, 'POST'),
  })
  const askNoCode = () => confirm({
    title: 'ปิดรหัสเข้าร่วม?',
    text: 'นักศึกษาจะเข้าร่วมเองไม่ได้จนกว่าจะเปิดใช้รหัสใหม่ แต่คุณยังเพิ่มนักศึกษาเองได้',
    action: 'ปิดรหัส',
    danger: true,
    run: () => send('ปิดรหัสเข้าร่วมแล้ว', `${path}/join-code`, 'DELETE'),
  })
  const askRemove = (student: Student) => confirm({
    title: 'นำนักศึกษาออกจากกลุ่ม?',
    text: `${student.full_name} (${student.email}) จะไม่เห็นวิชานี้อีก บัญชียังใช้งานได้ตามปกติ`,
    action: 'นำออก',
    danger: true,
    run: () => send('นำนักศึกษาออกแล้ว', `${path}/students/${student.id}`, 'DELETE'),
  })
  const students = `${path}/students${search && `?${new URLSearchParams({ search })}`}`

  return (
    <>
      <PageHeader
        title={`กลุ่ม ${section.name}`}
        badge={closed && <ClosedBadge />}
        description={`ภาคเรียน ${section.term} ผู้สอน ${section.teacher.full_name}`}
        crumbs={[
          { to: '/courses', label: 'รายวิชา' },
          { to: `/courses/${section.course_id}`, label: courseTitle(section.course_code, section.course_name) },
        ]}
        actions={
          <>
            <button type="button" className="btn btn-quiet" onClick={() => setEditing(true)}>แก้ไขกลุ่ม</button>
            <button type="button" className="btn btn-quiet" onClick={askToggle}>{section.is_closed ? 'เปิดกลุ่ม' : 'ปิดกลุ่ม'}</button>
          </>
        }
      />

      <div className="columns">
        <section className="panel" data-aos="fade-up">
          <h2>รหัสเข้าร่วม</h2>
          {section.join_code ? (
            <>
              <p className="secret"><code>{section.join_code}</code></p>
              <div className="buttons">
                <button type="button" className="btn btn-quiet btn-sm" onClick={() => navigator.clipboard.writeText(section.join_code ?? '').then(() => toast('คัดลอกรหัสแล้ว'))}>คัดลอก</button>
                <button type="button" className="btn btn-quiet btn-sm" onClick={askNewCode}>เปลี่ยนรหัส</button>
                <button type="button" className="btn btn-quiet btn-sm" onClick={askNoCode}>ปิดรหัส</button>
              </div>
            </>
          ) : (
            <>
              <p>ปิดรหัสอยู่ นักศึกษาเข้าร่วมเองไม่ได้</p>
              <button type="button" className="btn btn-primary btn-sm" onClick={askNewCode}>เปิดใช้รหัสใหม่</button>
            </>
          )}
        </section>
        <AddStudent path={path} closed={closed} showImport={user.role === 'admin'} sectionId={section.id} onAdded={(name) => done(`เพิ่ม ${name} แล้ว`)} />
      </div>

      <section className="block" data-aos="fade-up">
        <div className="section-head">
          <h2>นักศึกษา {section.student_count} คน</h2>
          <SearchBox label="ค้นหานักศึกษา" onSearch={setSearch} value={search} />
        </div>
        <PagedList<Student> key={students} path={students} version={version} empty={search ? <EmptyState art="search" title="ไม่พบนักศึกษาที่ค้นหา" /> : <EmptyState art="people" title="ยังไม่มีนักศึกษาในกลุ่มนี้">แจ้งรหัสเข้าร่วมให้นักศึกษา หรือเพิ่มทีละคนด้วยอีเมลหรือรหัสนักศึกษา</EmptyState>}>
          {(items) => (
            <div className="sheet"><table className="rows">
              <thead>
                <tr>
                  <th scope="col">รหัสนักศึกษา</th>
                  <th scope="col">ชื่อ</th>
                  <th scope="col">อีเมล</th>
                  <th scope="col"><span className="visually-hidden">จัดการ</span></th>
                </tr>
              </thead>
              <tbody>
                {items.map((student) => (
                  <OpenRow key={student.id} to={`/students/${student.id}`}>
                    <td data-label="รหัสนักศึกษา">{student.student_code ?? '-'}</td>
                    <td data-label="ชื่อ"><StudentName student={student}>{!student.is_active && 'บัญชีปิดใช้งาน'}</StudentName></td>
                    <td data-label="อีเมล">{student.email}</td>
                    <td className="actions">
                      <div><button type="button" className="btn btn-quiet btn-sm" onClick={() => askRemove(student)}>นำออก</button></div>
                    </td>
                  </OpenRow>
                ))}
              </tbody>
            </table></div>
          )}
        </PagedList>
      </section>

      {editing && (
        <FormDialog title="แก้ไขกลุ่มเรียน" submitLabel="บันทึก" onSubmit={(values) => send('บันทึกกลุ่มเรียนแล้ว', path, 'PATCH', courseBody(values))} onClose={() => setEditing(false)}>
          <SectionFields section={section} teacher={section.teacher} />
        </FormDialog>
      )}
    </>
  )
}

interface AddProps {
  path: string
  sectionId: number
  closed: boolean
  showImport: boolean
  onAdded: (name: string) => void
}

function AddStudent({ path, sectionId, closed, showImport, onAdded }: AddProps) {
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    setBusy(true)
    setError(undefined)
    try {
      const body = Object.fromEntries(new FormData(form))
      const student = await api<Student>(`${path}/students`, { method: 'POST', body })
      form.reset()
      onAdded(student.full_name)
    } catch (problem) {
      setError(errorText(problem))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel" data-aos="fade-up">
      <h2>เพิ่มนักศึกษา</h2>
      {closed ? (
        <p className="mb-0">วิชาหรือกลุ่มนี้ปิดอยู่ จึงเพิ่มนักศึกษาไม่ได้</p>
      ) : (
        <form onSubmit={submit}>
          {error && <div className="alert alert-danger" role="alert">{error}</div>}
          <Field label="อีเมลหรือรหัสนักศึกษา" name="student" maxLength={255} autoComplete="off" required />
          <div className="buttons">
            <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>เพิ่ม</button>
            {showImport && <Link className="btn btn-quiet btn-sm" to={`/users/import?section=${sectionId}`}>สร้างบัญชีใหม่จาก CSV</Link>}
          </div>
        </form>
      )}
    </section>
  )
}
