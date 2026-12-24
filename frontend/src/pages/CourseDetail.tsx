import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, type Course, type Section } from '../api'
import { useUser } from '../auth'
import { CourseFields, SectionFields } from '../components/CourseFields'
import { FormDialog } from '../components/FormDialog'
import { PagedList } from '../components/PagedList'
import { ErrorState, Loading } from '../components/States'
import { courseBody } from '../courseBody'
import { useToast } from '../toast'
import { useApi } from '../useApi'

export function CourseDetail() {
  const { id } = useParams()
  const user = useUser()
  const toast = useToast()
  const path = `/courses/${id}`
  const { data: course, error, retry, reload } = useApi<Course>(path)
  const [version, setVersion] = useState(0)
  const [dialog, setDialog] = useState<'edit' | 'status' | 'section' | null>(null)

  if (error) return <ErrorState message={error} onRetry={retry} />
  if (!course) return <Loading />

  const done = (text: string) => {
    toast(text)
    reload()
    setVersion((n) => n + 1)
  }
  const edit = (values: Record<string, string>) =>
    api(path, { method: 'PATCH', body: courseBody(values) }).then(() => done('บันทึกวิชาแล้ว'))
  const toggle = () =>
    api(`${path}/status`, { method: 'PATCH', body: { is_closed: !course.is_closed } })
      .then(() => done(course.is_closed ? 'เปิดวิชาแล้ว' : 'ปิดวิชาแล้ว'))
  const addSection = (values: Record<string, string>) =>
    api(`${path}/sections`, { method: 'POST', body: courseBody(values) }).then(() => done('เพิ่มกลุ่มเรียนแล้ว'))
  const close = () => setDialog(null)

  return (
    <>
      <p className="crumb"><Link to="/courses">รายวิชา</Link></p>
      <div className="page-head">
        <h1>
          {course.code} {course.name} {course.is_closed && <span className="off">ปิดแล้ว</span>}
          <small>ผู้รับผิดชอบ {course.teacher.full_name}</small>
        </h1>
        {course.can_edit && (
          <>
            <button type="button" className="btn btn-outline-primary" onClick={() => setDialog('edit')}>แก้ไขวิชา</button>
            <button type="button" className={`btn ${course.is_closed ? 'btn-outline-primary' : 'btn-outline-danger'}`} onClick={() => setDialog('status')}>
              {course.is_closed ? 'เปิดวิชา' : 'ปิดวิชา'}
            </button>
          </>
        )}
      </div>
      <section className="panel">
        <div className="page-head">
          <h2>กลุ่มเรียน</h2>
          {course.can_edit && <button type="button" className="btn btn-primary" onClick={() => setDialog('section')}>เพิ่มกลุ่มเรียน</button>}
        </div>
        <PagedList<Section> path={`${path}/sections`} version={version} icon="bi-people" empty="ยังไม่มีกลุ่มเรียนที่คุณสอนในวิชานี้">
          {(sections) => (
            <table className="table rows">
              <thead>
                <tr>
                  <th scope="col">กลุ่ม</th>
                  <th scope="col">ภาคเรียน</th>
                  <th scope="col">ผู้สอน</th>
                  <th scope="col">นักศึกษา</th>
                  <th scope="col">สถานะ</th>
                </tr>
              </thead>
              <tbody>
                {sections.map((section) => (
                  <tr key={section.id}>
                    <td data-label="กลุ่ม"><Link to={`/sections/${section.id}`}>{section.name}</Link></td>
                    <td data-label="ภาคเรียน">{section.term}</td>
                    <td data-label="ผู้สอน">{section.teacher.full_name}</td>
                    <td data-label="นักศึกษา">{section.student_count} คน</td>
                    <td data-label="สถานะ">{section.is_closed ? <span className="off">ปิดแล้ว</span> : 'เปิดอยู่'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </PagedList>
      </section>

      {dialog === 'edit' && (
        <FormDialog title="แก้ไขวิชา" submitLabel="บันทึก" onSubmit={edit} onClose={close}>
          <CourseFields course={course} teacher={course.teacher} />
        </FormDialog>
      )}
      {dialog === 'section' && (
        <FormDialog title="เพิ่มกลุ่มเรียน" submitLabel="เพิ่มกลุ่มเรียน" onSubmit={addSection} onClose={close}>
          <SectionFields teacher={user.role === 'admin' ? course.teacher : user} />
        </FormDialog>
      )}
      {dialog === 'status' && (
        <FormDialog title={course.is_closed ? 'เปิดวิชานี้?' : 'ปิดวิชานี้?'} submitLabel={course.is_closed ? 'เปิดวิชา' : 'ปิดวิชา'} danger={!course.is_closed} onSubmit={toggle} onClose={close}>
          <p>{course.is_closed ? 'นักศึกษาจะเข้าร่วมกลุ่มที่เปิดอยู่ได้อีกครั้ง' : 'ทุกกลุ่มในวิชานี้จะรับนักศึกษาเพิ่มไม่ได้ ข้อมูลเดิมยังอยู่ครบ และเปิดกลับได้ภายหลัง'}</p>
        </FormDialog>
      )}
    </>
  )
}
