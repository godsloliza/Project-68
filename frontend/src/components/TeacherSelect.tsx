import { apiAll, type Person, type User } from '../api'
import { useUser } from '../auth'
import { useApi } from '../useApi'
import { Select } from './Field'

const loadAll = (path: string) => apiAll<User>(path)

/** แสดงเฉพาะ admin เพราะอาจารย์กำหนดผู้สอนคนอื่นไม่ได้ */
export function TeacherSelect({ label, current }: { label: string; current: Person }) {
  return useUser().role === 'admin' ? <Options label={label} current={current} /> : null
}

function Options({ label, current }: { label: string; current: Person }) {
  const { data, error } = useApi('/users?role=teacher&status=active', loadAll)
  const others = data?.filter((teacher) => teacher.id !== current.id) ?? []
  return (
    <>
      <Select label={label} name="teacher_id" defaultValue={current.id}>
        <option value={current.id}>{current.full_name}</option>
        {others.map((teacher) => (
          <option key={teacher.id} value={teacher.id}>{teacher.full_name} ({teacher.email})</option>
        ))}
      </Select>
      {error && <p className="text-danger" role="alert">โหลดรายชื่ออาจารย์ไม่ได้: {error}</p>}
    </>
  )
}
