import { useCallback, useState } from 'react'
import { Link } from 'react-router'
import { confirm, toast } from '../alerts'
import { api, type Role, type TemporaryPassword, type User } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'
import { Avatar, StudentName } from '../components/Avatar'
import { Badge } from '../components/Badge'
import { Field, Select } from '../components/Field'
import { FormDialog } from '../components/FormDialog'
import { RowMenu } from '../components/Menu'
import { FilterBar } from '../components/FilterBar'
import { OpenRow } from '../components/OpenRow'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { SearchBox } from '../components/SearchBox'
import { SortHeader } from '../components/SortHeader'
import { EmptyState } from '../components/States'
import { useFilters } from '../useFilters'

const ROLE_OPTIONS = Object.entries(ROLE_NAMES).map(([value, label]) => (
  <option key={value} value={value}>{label}</option>
))

export function Users() {
  const me = useUser()
  const { setUser } = useAuth()
  const { get, set } = useFilters()
  const [role, status, search] = [get('role'), get('status'), get('q')]
  const setSearch = useCallback((q: string) => set({ q }), [set])
  const [sort, setSort] = useState('')
  const [version, setVersion] = useState(0)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<User | null>(null)
  const [issued, setIssued] = useState<TemporaryPassword | null>(null)

  const query = new URLSearchParams()
  if (sort) query.set('sort', sort)
  if (search) query.set('search', search)
  if (role) query.set('role', role)
  if (status) query.set('status', status)
  const path = `/users?${query}`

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

  const askPicture = (user: User) => confirm({
    title: 'นำรูปโปรไฟล์ออก?',
    text: `รูปของ ${user.full_name} จะถูกลบ เจ้าของบัญชีตั้งรูปใหม่ได้`,
    action: 'นำออก',
    danger: true,
    run: async () => {
      await api(`/users/${user.id}/avatar`, { method: 'DELETE' })
      done('นำรูปโปรไฟล์ออกแล้ว')
    },
  })

  const askToggle = (user: User) => confirm({
    title: user.is_active ? 'ปิดใช้งานบัญชีนี้?' : 'เปิดใช้งานบัญชีนี้?',
    text: `${user.full_name} (${user.email}) ${user.is_active ? 'จะถูกออกจากระบบทันทีและเข้าใช้งานไม่ได้ ข้อมูลและประวัติเดิมยังอยู่ครบ' : 'จะเข้าสู่ระบบได้อีกครั้งด้วยรหัสผ่านเดิม'}`,
    action: user.is_active ? 'ปิดใช้งาน' : 'เปิดใช้งาน',
    danger: user.is_active,
    run: () => toggle(user),
  })
  async function remove(user: User) {
    await api(`/users/${user.id}`, { method: 'DELETE' })
    done('ลบบัญชีแล้ว')
  }
  const askRemove = (user: User) => confirm({
    title: 'ลบบัญชีนี้ถาวร?',
    text: `${user.full_name} (${user.email}) จะหายไปและกู้คืนไม่ได้ ลบได้เฉพาะบัญชีที่ยังไม่เคยเข้าใช้และไม่อยู่ในกลุ่มเรียนใด บัญชีที่มีประวัติแล้วให้ปิดใช้งานแทน`,
    action: 'ลบถาวร',
    danger: true,
    run: () => remove(user),
  })
  const askPassword = (user: User) => confirm({
    title: 'ออกรหัสผ่านชั่วคราวใหม่?',
    text: `รหัสผ่านเดิมของ ${user.full_name} (${user.email}) จะใช้ไม่ได้ทันที`,
    action: 'ออกรหัสผ่าน',
    danger: true,
    run: () => resetPassword(user),
  })

  return (
    <>
      <PageHeader
        title="ผู้ใช้"
        description="บัญชีทั้งหมดในระบบ บัญชีที่ไม่ใช้แล้วให้ปิดใช้งานเพื่อเก็บประวัติไว้ บัญชีที่สร้างผิดและยังไม่เคยใช้ลบได้"
        actions={
          <>
            <Link className="btn btn-quiet" to="/users/import">นำเข้าจาก CSV</Link>
            <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>เพิ่มผู้ใช้</button>
          </>
        }
      />
      <FilterBar
        applied={[
          search && { label: `ค้นหา “${search}”`, clear: () => setSearch('') },
          role && { label: ROLE_NAMES[role as keyof typeof ROLE_NAMES] ?? role, clear: () => set({ role: '' }) },
          status && { label: status === 'active' ? 'ใช้งานได้' : 'ปิดใช้งาน', clear: () => set({ status: '' }) },
        ]}
        onClear={() => set({ q: '', role: '', status: '' })}
      >
        <SearchBox label="ค้นหาชื่อ อีเมล หรือรหัสนักศึกษา" onSearch={setSearch} value={search} />
        <select className="form-select" aria-label="สิทธิ์" value={role} onChange={(event) => set({ role: event.target.value })}>
          <option value="">ทุกสิทธิ์</option>
          {ROLE_OPTIONS}
        </select>
        <select className="form-select" aria-label="สถานะ" value={status} onChange={(event) => set({ status: event.target.value })}>
          <option value="">ทุกสถานะ</option>
          <option value="active">ใช้งานได้</option>
          <option value="disabled">ปิดใช้งาน</option>
        </select>
      </FilterBar>
      <PagedList<User> key={path} path={path} unit="บัญชี" version={version} empty={<EmptyState art="search" title="ไม่พบผู้ใช้ที่ตรงกับตัวกรองนี้">ลองลดตัวกรอง หรือค้นหาด้วยอีเมล</EmptyState>}>
          {(users) => (
            <div className="sheet"><table className="rows">
              <thead>
                <tr>
                  <SortHeader label="ชื่อ" value="name" sort={sort} onSort={setSort} />
                  <SortHeader label="รหัสนักศึกษา" value="student_code" sort={sort} onSort={setSort} />
                  <th scope="col">สิทธิ์</th>
                  <th scope="col">สถานะ</th>
                  <th scope="col"><span className="visually-hidden">จัดการ</span></th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <OpenRow key={user.id} to={user.role === 'student' ? `/students/${user.id}` : undefined}>
                    <td data-label="ชื่อ">{user.role === 'student' ? <StudentName student={user}>{user.email}</StudentName> : <span className="who"><Avatar person={user} /><span>{user.full_name}<small>{user.email}</small></span></span>}</td>
                    <td data-label="รหัสนักศึกษา">{user.student_code ?? '-'}</td>
                    <td data-label="สิทธิ์">{ROLE_NAMES[user.role]}</td>
                    <td data-label="สถานะ">
                      {user.is_active ? <Badge tone="good" icon="bi-check-circle">ใช้งานได้</Badge> : <Badge icon="bi-slash-circle">ปิดใช้งาน</Badge>}
                      {user.must_change_password && <small>ยังไม่ได้ตั้งรหัสผ่านเอง</small>}
                    </td>
                    <td className="actions">
                      <div>
                        <button type="button" className="btn btn-quiet btn-sm" onClick={() => setEditing(user)}>แก้ไข</button>
                        {user.id !== me.id && (
                          <RowMenu label={`คำสั่งอื่นของ ${user.full_name}`}>
                            <button type="button" onClick={() => askPassword(user)}>ออกรหัสผ่านใหม่</button>
                            {user.avatar && <button type="button" onClick={() => askPicture(user)}>นำรูปโปรไฟล์ออก</button>}
                            <button type="button" className={user.is_active ? 'danger' : ''} onClick={() => askToggle(user)}>
                              {user.is_active ? 'ปิดใช้งาน' : 'เปิดใช้งาน'}
                            </button>
                            <button type="button" className="danger" onClick={() => askRemove(user)}>ลบถาวร</button>
                          </RowMenu>
                        )}
                      </div>
                    </td>
                  </OpenRow>
                ))}
              </tbody>
            </table></div>
          )}
        </PagedList>

      {creating && (
        <FormDialog title="เพิ่มผู้ใช้" submitLabel="สร้างบัญชี" onSubmit={create} onClose={() => setCreating(false)}>
          <UserFields role="student" />
        </FormDialog>
      )}
      {editing && (
        <FormDialog title="แก้ไขบัญชี" submitLabel="บันทึก" onSubmit={(values) => edit(editing, values)} onClose={() => setEditing(null)}>
          <UserFields user={editing} role={editing.role} />
        </FormDialog>
      )}
      {issued && <IssuedPassword issued={issued} onClose={() => setIssued(null)} />}
    </>
  )
}

function UserFields({ user, role }: { user?: User; role: Role }) {
  return (
    <>
      <Field label="ชื่อ-นามสกุล" name="full_name" defaultValue={user?.full_name} maxLength={255} required />
      <Field label="อีเมล" name="email" type="email" defaultValue={user?.email} maxLength={255} required />
      <Field label="รหัสนักศึกษา" help="เว้นว่างได้" name="student_code" defaultValue={user?.student_code ?? ''} maxLength={20} pattern="[A-Za-z0-9][A-Za-z0-9\-]*" title="ใช้ได้เฉพาะ A-Z 0-9 และ -" />
      <Select label="สิทธิ์" name="role" defaultValue={role}>{ROLE_OPTIONS}</Select>
    </>
  )
}

function IssuedPassword({ issued, onClose }: { issued: TemporaryPassword; onClose: () => void }) {
  const copy = () => navigator.clipboard.writeText(issued.temporary_password).then(() => toast('คัดลอกรหัสผ่านแล้ว'))
  return (
    <FormDialog title="รหัสผ่านชั่วคราว" submitLabel="คัดลอกแล้วปิด" cancelLabel="ปิด" onSubmit={copy} onClose={onClose}>
      <p>ส่งรหัสนี้ให้ {issued.user.full_name} ({issued.user.email}) ระบบแสดงครั้งเดียว และผู้ใช้ต้องตั้งรหัสใหม่เมื่อเข้าสู่ระบบครั้งแรก</p>
      <p className="secret"><code>{issued.temporary_password}</code></p>
    </FormDialog>
  )
}
