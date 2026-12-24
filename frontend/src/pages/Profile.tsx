import { useState, type FormEvent } from 'react'
import { api, errorText, type User } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'

type Result = { ok: boolean; text: string }

function Message({ result }: { result?: Result }) {
  if (!result) return null
  return (
    <div className={`alert ${result.ok ? 'alert-success' : 'alert-danger'}`} role={result.ok ? 'status' : 'alert'}>
      {result.text}
    </div>
  )
}

export function Profile() {
  return (
    <>
      <h1>บัญชีของฉัน</h1>
      <div className="forms">
        <ProfileForm />
        <PasswordForm />
      </div>
    </>
  )
}

function ProfileForm() {
  const user = useUser()
  const { setUser } = useAuth()
  const [result, setResult] = useState<Result>()
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const full_name = new FormData(event.currentTarget).get('full_name')
    setBusy(true)
    try {
      setUser(await api<User>('/auth/me', { method: 'PATCH', body: { full_name } }))
      setResult({ ok: true, text: 'บันทึกชื่อแล้ว' })
    } catch (problem) {
      setResult({ ok: false, text: errorText(problem) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" onSubmit={submit}>
      <h2>ข้อมูลส่วนตัว</h2>
      <Message result={result} />
      <dl className="facts">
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

function checkPassword(next: string, repeat: string): string | null {
  if (next.length < 8) return 'รหัสผ่านใหม่ต้องยาวอย่างน้อย 8 ตัวอักษร'
  if (new TextEncoder().encode(next).length > 72) {
    return 'รหัสผ่านใหม่ยาวเกินไป ใช้ได้ไม่เกิน 72 ตัวอักษรอังกฤษ หรือ 24 ตัวอักษรไทย'
  }
  return next === repeat ? null : 'รหัสผ่านใหม่ทั้งสองช่องไม่ตรงกัน'
}

function PasswordForm() {
  const [result, setResult] = useState<Result>()
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form)) as Record<string, string>
    const problem = checkPassword(values.new_password, values.repeat)
    if (problem) {
      setResult({ ok: false, text: problem })
      return
    }
    setBusy(true)
    try {
      const { current_password, new_password } = values
      await api('/auth/password', { method: 'POST', body: { current_password, new_password } })
      form.reset()
      setResult({ ok: true, text: 'เปลี่ยนรหัสผ่านแล้ว อุปกรณ์อื่นที่เข้าสู่ระบบไว้จะต้องเข้าสู่ระบบใหม่' })
    } catch (failure) {
      setResult({ ok: false, text: errorText(failure) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" onSubmit={submit}>
      <h2>เปลี่ยนรหัสผ่าน</h2>
      <Message result={result} />
      <label className="form-label" htmlFor="current_password">รหัสผ่านปัจจุบัน</label>
      <input id="current_password" name="current_password" type="password" className="form-control mb-3" autoComplete="current-password" required />
      <label className="form-label" htmlFor="new_password">รหัสผ่านใหม่</label>
      <input id="new_password" name="new_password" type="password" className="form-control" autoComplete="new-password" aria-describedby="password-help" required />
      <p id="password-help" className="form-text mb-3">อย่างน้อย 8 ตัวอักษร</p>
      <label className="form-label" htmlFor="repeat">รหัสผ่านใหม่อีกครั้ง</label>
      <input id="repeat" name="repeat" type="password" className="form-control mb-3" autoComplete="new-password" required />
      <button type="submit" className="btn btn-primary" disabled={busy}>เปลี่ยนรหัสผ่าน</button>
    </form>
  )
}
