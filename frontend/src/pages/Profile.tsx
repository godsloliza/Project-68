import { useState, type FormEvent } from 'react'
import { api, errorText, type User } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'
import { PageHeader } from '../components/PageHeader'
import { PasswordForm } from '../components/PasswordForm'
import { useToast } from '../toast'

export function Profile() {
  const toast = useToast()
  return (
    <>
      <PageHeader title="บัญชีของฉัน" />
      <div className="columns reading">
        <ProfileForm />
        <section className="panel">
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

function ProfileForm() {
  const user = useUser()
  const { setUser } = useAuth()
  const toast = useToast()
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
    <form className="panel" onSubmit={submit}>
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
