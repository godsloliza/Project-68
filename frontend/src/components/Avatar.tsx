import { useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import type { Person } from '../api'

/** ตัวอักษรแรกที่ไม่ใช่สระหน้า เช่น "เมฆ" ได้ "ม" */
const initial = (name: string) => [...name].find((letter) => !'เแโใไ'.includes(letter)) ?? ''

/** รูปเป็นของประกอบ ชื่ออยู่ข้าง ๆ เสมอ จึงไม่ต้องอ่านซ้ำ ถ้าโหลดรูปไม่ได้ใช้ตัวอักษรแทน */
export function Avatar({ person, large }: { person: Person; large?: boolean }) {
  const [broken, setBroken] = useState<string>()
  const { avatar } = person
  return (
    <span className={large ? 'avatar large' : 'avatar'} aria-hidden="true">
      {avatar && broken !== avatar
        ? <img src={`/api/users/${person.id}/avatar?v=${avatar}`} alt="" loading="lazy" onError={() => setBroken(avatar)} />
        : initial(person.full_name)}
    </span>
  )
}

/** ชื่อนักศึกษาในตารางของผู้สอน พาไปหน้ารายละเอียดของคนนั้น */
export function StudentName({ student, children }: { student: Person; children?: ReactNode }) {
  return (
    <span className="who">
      <Avatar person={student} />
      <span><Link to={`/students/${student.id}`}>{student.full_name}</Link>{children && <small>{children}</small>}</span>
    </span>
  )
}
