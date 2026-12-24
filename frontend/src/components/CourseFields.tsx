import type { Course, Person, Section } from '../api'
import { Field } from './Field'
import { TeacherSelect } from './TeacherSelect'

export function CourseFields({ course, teacher }: { course?: Course; teacher: Person }) {
  return (
    <>
      <Field label="รหัสวิชา" name="code" defaultValue={course?.code} maxLength={20} required autoFocus />
      <Field label="ชื่อวิชา" name="name" defaultValue={course?.name} maxLength={255} required />
      <TeacherSelect label="ผู้รับผิดชอบวิชา" current={teacher} />
    </>
  )
}

export function SectionFields({ section, teacher }: { section?: Section; teacher: Person }) {
  return (
    <>
      <Field label="ชื่อกลุ่ม" name="name" defaultValue={section?.name} maxLength={50} required autoFocus />
      <Field label="ภาคเรียน" help="เช่น 1/2569" name="term" defaultValue={section?.term} maxLength={20} required />
      <TeacherSelect label="ผู้สอน" current={teacher} />
    </>
  )
}
