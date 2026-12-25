import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, type Assignment, type Course, type Section } from '../api'
import { useUser } from '../auth'
import { Avatar } from '../components/Avatar'
import { AssignmentTable } from '../components/AssignmentTable'
import { Badge, ClosedBadge } from '../components/Badge'
import { CourseFields, SectionFields } from '../components/CourseFields'
import { FormDialog } from '../components/FormDialog'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { courseBody } from '../courseBody'
import { useApi } from '../useApi'
import { courseTitle } from '../course'

export function CourseDetail() {
  const { id } = useParams()
  const user = useUser()
  const path = `/courses/${id}`
  const { data: course, error, status, retry, reload } = useApi<Course>(path)
  const [version, setVersion] = useState(0)
  const [dialog, setDialog] = useState<'edit' | 'section' | null>(null)

  if (error) return <ErrorState message={error} status={status} onRetry={retry} />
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
  const askToggle = () => confirm({
    title: course.is_closed ? 'เปิดวิชานี้?' : 'ปิดวิชานี้?',
    text: course.is_closed ? 'นักศึกษาจะเข้าร่วมกลุ่มที่เปิดอยู่ได้อีกครั้ง' : 'ทุกกลุ่มในวิชานี้จะรับนักศึกษาเพิ่มไม่ได้ ข้อมูลเดิมยังอยู่ครบ และเปิดกลับได้ภายหลัง',
    action: course.is_closed ? 'เปิดวิชา' : 'ปิดวิชา',
    danger: !course.is_closed,
    run: toggle,
  })
  const addSection = (values: Record<string, string>) =>
    api(`${path}/sections`, { method: 'POST', body: courseBody(values) }).then(() => done('เพิ่มกลุ่มเรียนแล้ว'))
  const close = () => setDialog(null)

  return (
    <>
      <PageHeader
        title={courseTitle(course.code, course.name)}
        badge={course.is_closed && <ClosedBadge />}
        description={`ผู้รับผิดชอบ ${course.teacher.full_name}`}
        crumbs={[{ to: '/courses', label: 'รายวิชา' }]}
        actions={
          course.can_edit && (
            <>
              <button type="button" className="btn btn-quiet" onClick={() => setDialog('edit')}>แก้ไขวิชา</button>
              <button type="button" className="btn btn-quiet" onClick={askToggle}>{course.is_closed ? 'เปิดวิชา' : 'ปิดวิชา'}</button>
              {!course.is_closed && <Link className="btn btn-primary" to={`/assignments/new?course=${course.id}`}>สร้างงาน</Link>}
            </>
          )
        }
      />
      <section className="block" data-aos="fade-up">
        <div className="section-head">
          <h2>กลุ่มเรียน</h2>
          {course.can_edit && <button type="button" className="btn btn-quiet btn-sm" onClick={() => setDialog('section')}>เพิ่มกลุ่มเรียน</button>}
        </div>
        <PagedList<Section> path={`${path}/sections`} version={version} empty={<EmptyState art="people" title="ยังไม่มีกลุ่มเรียนที่คุณสอนในวิชานี้">เพิ่มกลุ่มเรียนเพื่อรับรหัสเข้าร่วมและมอบหมายงาน</EmptyState>}>
          {(sections) => (
            <div className="sheet"><table className="rows">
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
                  <OpenRow key={section.id} to={`/sections/${section.id}`}>
                    <td data-label="กลุ่ม"><Link to={`/sections/${section.id}`}>{section.name}</Link></td>
                    <td data-label="ภาคเรียน">{section.term}</td>
                    <td data-label="ผู้สอน"><span className="who inline"><Avatar person={section.teacher} /><span>{section.teacher.full_name}</span></span></td>
                    <td data-label="นักศึกษา">{section.student_count} คน</td>
                    <td data-label="สถานะ">{section.is_closed ? <ClosedBadge /> : <Badge tone="good" icon="bi-unlock">เปิดอยู่</Badge>}</td>
                  </OpenRow>
                ))}
              </tbody>
            </table></div>
          )}
        </PagedList>
      </section>
      <section className="block" data-aos="fade-up">
        <div className="section-head">
          <h2>งาน</h2>
          <Link to={`/assignments?course=${course.id}`}>ดูงานทั้งหมด</Link>
        </div>
        <PagedList<Assignment>
          path={`/assignments?course_id=${course.id}`}
          empty={<EmptyState art="people" title="ยังไม่มีงานในวิชานี้">{course.can_edit ? 'สร้างงานเป็นฉบับร่างไว้ก่อนได้ นักศึกษาจะยังไม่เห็นจนกว่าจะเผยแพร่' : undefined}</EmptyState>}
        >
          {(items) => <AssignmentTable items={items} />}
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
    </>
  )
}
