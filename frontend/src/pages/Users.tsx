import { useState } from 'react'
import { Link } from 'react-router'
import { api, type Role, type TemporaryPassword, type User } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'
import { Field, Select } from '../components/Field'
import { FormDialog } from '../components/FormDialog'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { useToast } from '../toast'

type Action = 'edit' | 'status' | 'password'

const ROLE_OPTIONS = Object.entries(ROLE_NAMES).map(([value, label]) => (
  <option key={value} value={value}>{label}</option>
))

export function Users() {
  const me = useUser()
  const { setUser } = useAuth()
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [version, setVersion] = useState(0)
  const [creating, setCreating] = useState(false)
  const [selected, setSelected] = useState<{ user: User; action: Action } | null>(null)
  const [issued, setIssued] = useState<TemporaryPassword | null>(null)

  const query = new URLSearchParams()
  if (search) query.set('search', search)
  if (role) query.set('role', role)
  if (status) query.set('status', status)
  const path = `/users?${query}`

  const close = () => setSelected(null)
  const done = (text: string) => {
    toast(text)
    setVersion((n) => n + 1)
  }

  async function create({ role: newRole, ...values }: Record<string, string>) {
    setIssued(await api<TemporaryPassword>('/users', { method: 'POST', body: { ...values, role: newRole } }))
    done('สร้างบัญชีแล้ว')
  }

  async function edit(user: User, { role: newRole, ...values }: Record<string, string>) {
    const saved = await api<User>(`/users/${user.id}`, { method: 'PATCH', body: values })
    if (saved.id === me.id) setUser(saved)
    if (newRole !== user.role) {
      await api(`/users/${user.id}/role`, { method: 'PATCH', body: { role: newRole } })
    }
    done('บันทึกบัญชีแล้ว')
  }

  async function toggle(user: User) {
    await api(`/users/${user.id}/status`, { method: 'PATCH', body: { is_active: !user.is_active } })
    done(user.is_active ? 'ปิดใช้งานบัญชีแล้ว' : 'เปิดใช้งานบัญชีแล้ว')
  }

  async function resetPassword(user: User) {
    setIssued(await api<TemporaryPassword>(`/users/${user.id}/temporary-password`, { method: 'POST' }))
    done('ออกรหัสผ่านชั่วคราวแล้ว')
  }

  return (
    <>
      <div className="page-head">
        <h1>ผู้ใช้</h1>
        <Link className="btn btn-outline-primary" to="/users/import">นำเข้าจาก CSV</Link>
        <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>เพิ่มผู้ใช้</button>
      </div>
      <div className="filter">
        <SearchBox label="ค้นหาชื่อ อีเมล หรือรหัสนักศึกษา" onSearch={setSearch} />
        <select className="form-select" aria-label="สิทธิ์" value={role} onChange={(event) => setRole(event.target.value)}>
          <option value="">ทุกสิทธิ์</option>
          {ROLE_OPTIONS}
        </select>
        <select className="form-select" aria-label="สถานะ" value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">ทุกสถานะ</option>
          <option value="active">ใช้งานได้</option>
          <option value="disabled">ปิดใช้งาน</option>
        </select>
      </div>
      <section className="panel">
        <PagedList<User> key={path} path={path} version={version} icon="bi-people" empty="ไม่พบผู้ใช้ที่ตรงกับตัวกรองนี้">
          {(users) => (
            <table className="table rows">
              <thead>
                <tr>
                  <th scope="col">ชื่อ</th>
                  <th scope="col">รหัสนักศึกษา</th>
                  <th scope="col">สิทธิ์</th>
                  <th scope="col">สถานะ</th>
                  <th scope="col"><span className="visually-hidden">จัดการ</span></th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id}>
                    <td data-label="ชื่อ">{user.full_name}<small>{user.email}</small></td>
                    <td data-label="รหัสนักศึกษา">{user.student_code ?? '-'}</td>
                    <td data-label="สิทธิ์">{ROLE_NAMES[user.role]}</td>
                    <td data-label="สถานะ">
                      {user.is_active ? 'ใช้งานได้' : <span className="off">ปิดใช้งาน</span>}
                      {user.must_change_password && <small>ยังไม่ได้ตั้งรหัสผ่านเอง</small>}
                    </td>
                    <td className="actions">
                      <button type="button" className="btn btn-outline-primary btn-sm" onClick={() => setSelected({ user, action: 'edit' })}>แก้ไข</button>
                      {user.id !== me.id && (
                        <>
                          <button type="button" className="btn btn-outline-primary btn-sm" onClick={() => setSelected({ user, action: 'password' })}>ออกรหัสผ่านใหม่</button>
                          <button type="button" className={`btn btn-sm ${user.is_active ? 'btn-outline-danger' : 'btn-outline-primary'}`} onClick={() => setSelected({ user, action: 'status' })}>
                            {user.is_active ? 'ปิดใช้งาน' : 'เปิดใช้งาน'}
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </PagedList>
      </section>

      {creating && (
        <FormDialog title="เพิ่มผู้ใช้" submitLabel="สร้างบัญชี" onSubmit={create} onClose={() => setCreating(false)}>
          <UserFields role="student" />
        </FormDialog>
      )}
      {selected?.action === 'edit' && (
        <FormDialog title="แก้ไขบัญชี" submitLabel="บันทึก" onSubmit={(values) => edit(selected.user, values)} onClose={close}>
          <UserFields user={selected.user} role={selected.user.role} />
        </FormDialog>
      )}
      {selected?.action === 'status' && (
        <FormDialog
          title={selected.user.is_active ? 'ปิดใช้งานบัญชีนี้?' : 'เปิดใช้งานบัญชีนี้?'}
          submitLabel={selected.user.is_active ? 'ปิดใช้งาน' : 'เปิดใช้งาน'}
          danger={selected.user.is_active}
          onSubmit={() => toggle(selected.user)}
          onClose={close}
        >
          <p>
            {selected.user.full_name} ({selected.user.email}){' '}
            {selected.user.is_active
              ? 'จะถูกออกจากระบบทันทีและเข้าใช้งานไม่ได้ ข้อมูลและประวัติเดิมยังอยู่ครบ'
              : 'จะเข้าสู่ระบบได้อีกครั้งด้วยรหัสผ่านเดิม'}
          </p>
        </FormDialog>
      )}
      {selected?.action === 'password' && (
        <FormDialog title="ออกรหัสผ่านชั่วคราวใหม่?" submitLabel="ออกรหัสผ่าน" danger onSubmit={() => resetPassword(selected.user)} onClose={close}>
          <p>รหัสผ่านเดิมของ {selected.user.full_name} ({selected.user.email}) จะใช้ไม่ได้ทันที</p>
        </FormDialog>
      )}
      {issued && <IssuedPassword issued={issued} onClose={() => setIssued(null)} />}
    </>
  )
}

function UserFields({ user, role }: { user?: User; role: Role }) {
  return (
    <>
      <Field label="ชื่อ-นามสกุล" name="full_name" defaultValue={user?.full_name} maxLength={255} required autoFocus />
      <Field label="อีเมล" name="email" type="email" defaultValue={user?.email} maxLength={255} required />
      <Field label="รหัสนักศึกษา" help="เว้นว่างได้" name="student_code" defaultValue={user?.student_code ?? ''} maxLength={20} pattern="[A-Za-z0-9][A-Za-z0-9\-]*" title="ใช้ได้เฉพาะ A-Z 0-9 และ -" />
      <Select label="สิทธิ์" name="role" defaultValue={role}>{ROLE_OPTIONS}</Select>
    </>
  )
}

function IssuedPassword({ issued, onClose }: { issued: TemporaryPassword; onClose: () => void }) {
  const toast = useToast()
  const copy = () => navigator.clipboard.writeText(issued.temporary_password).then(() => toast('คัดลอกรหัสผ่านแล้ว'))
  return (
    <FormDialog title="รหัสผ่านชั่วคราว" submitLabel="คัดลอกแล้วปิด" cancelLabel="ปิด" onSubmit={copy} onClose={onClose}>
      <p>ส่งรหัสนี้ให้ {issued.user.full_name} ({issued.user.email}) ระบบแสดงครั้งเดียว และผู้ใช้ต้องตั้งรหัสใหม่เมื่อเข้าสู่ระบบครั้งแรก</p>
      <p className="secret"><code>{issued.temporary_password}</code></p>
    </FormDialog>
  )
}
