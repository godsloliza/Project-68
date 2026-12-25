import { useState, type FormEvent } from 'react'
import { confirm, toast } from '../alerts'
import { api, errorText, type User } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'
import { Avatar } from '../components/Avatar'
import { AvatarEditor } from '../components/AvatarEditor'
import { PageHeader } from '../components/PageHeader'
import { PasswordForm } from '../components/PasswordForm'

export function Profile() {
  return (
    <>
      <PageHeader title="บัญชีของฉัน" />
      <Picture />
      <div className="columns">
        <ProfileForm />
        <section className="panel" data-aos="fade-up">
          <h2>เปลี่ยนรหัสผ่าน</h2>
          <PasswordForm
            currentLabel="รหัสผ่านปัจจุบัน"
            onChanged={() => toast('เปลี่ยนรหัสผ่านแล้ว อุปกรณ์อื่นที่เข้าสู่ระบบไว้จะต้องเข้าสู่ระบบใหม่')}
          />
        </section>
      </div>
    </>
  )
}

function Picture() {
  const user = useUser()
  const { setUser } = useAuth()
  const [editing, setEditing] = useState<'new' | 'current' | null>(null)
  const askRemove = () => confirm({
    title: 'ลบรูปโปรไฟล์?',
    text: 'ระบบจะแสดงตัวอักษรแรกของชื่อแทน',
    action: 'ลบรูป',
    danger: true,
    run: async () => {
      setUser(await api<User>('/auth/me/avatar', { method: 'DELETE' }))
      toast('ลบรูปโปรไฟล์แล้ว')
    },
  })
  return (
    <section className="panel person mb-4" aria-label="รูปโปรไฟล์">
      <Avatar person={user} large />
      <div>
        <h2>{user.full_name}</h2>
        <p>{ROLE_NAMES[user.role]}{user.student_code && ` รหัสนักศึกษา ${user.student_code}`}<br />{user.email}</p>
        <div className="buttons">
          <button type="button" className="btn btn-primary" onClick={() => setEditing('new')}>{user.avatar ? 'เปลี่ยนรูป' : 'เพิ่มรูปโปรไฟล์'}</button>
          {user.avatar && <button type="button" className="btn btn-quiet" onClick={() => setEditing('current')}>ปรับรูปเดิม</button>}
          {user.avatar && <button type="button" className="btn btn-link" onClick={askRemove}>ลบรูป</button>}
        </div>
        <p className="form-text mb-0">{user.role === 'student' ? 'อาจารย์ของคุณและผู้ดูแลระบบเห็นรูปนี้ เพื่อนร่วมชั้นไม่เห็น' : user.role === 'teacher' ? 'นักศึกษาในวิชาของคุณและผู้ดูแลระบบเห็นรูปนี้' : 'ผู้ดูแลระบบคนอื่นเห็นรูปนี้'}</p>
      </div>
      {editing && <AvatarEditor current={editing === 'current' ? `/api/users/${user.id}/avatar?v=${user.avatar}` : undefined} onSaved={(saved) => { setUser(saved); toast('บันทึกรูปโปรไฟล์แล้ว') }} onClose={() => setEditing(null)} />}
    </section>
  )
}

function ProfileForm() {
  const user = useUser()
  const { setUser } = useAuth()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const full_name = new FormData(event.currentTarget).get('full_name')
    setBusy(true)
    try {
      setUser(await api<User>('/auth/me', { method: 'PATCH', body: { full_name } }))
      setError(undefined)
      toast('บันทึกชื่อแล้ว')
    } catch (problem) {
      setError(errorText(problem))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" data-aos="fade-up" onSubmit={submit}>
      <h2>ข้อมูลส่วนตัว</h2>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <dl className="facts mb-3">
        <dt>อีเมล</dt>
        <dd>{user.email}</dd>
        <dt>สิทธิ์</dt>
        <dd>{ROLE_NAMES[user.role]}</dd>
      </dl>
      <label className="form-label" htmlFor="full_name">ชื่อ-นามสกุล</label>
      <input id="full_name" name="full_name" className="form-control mb-3" defaultValue={user.full_name} maxLength={255} autoComplete="name" required />
      <button type="submit" className="btn btn-primary" disabled={busy}>บันทึกชื่อ</button>
    </form>
  )
}
