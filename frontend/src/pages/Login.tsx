import { useState, type FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router'
import { api, errorText, type User } from '../api'
import { useAuth } from '../auth'

export function Login() {
  const { user, setUser } = useAuth()
  const location = useLocation()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={(location.state as { from?: string } | null)?.from ?? '/'} replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(undefined)
    try {
      setUser(await api<User>('/auth/login', { method: 'POST', body: Object.fromEntries(form) }))
    } catch (problem) {
      setError(errorText(problem))
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <section className="login-intro">
        <h1>ระบบตรวจโค้ดอัตโนมัติ</h1>
        <p>สำหรับรายวิชาเขียนโปรแกรม</p>
      </section>
      <section className="login-form">
        <form onSubmit={submit}>
          <h2>เข้าสู่ระบบ</h2>
          {error && <div className="alert alert-danger" role="alert">{error}</div>}
          <label className="form-label" htmlFor="email">อีเมล</label>
          <input id="email" name="email" type="email" className="form-control mb-3" autoComplete="username" required autoFocus />
          <label className="form-label" htmlFor="password">รหัสผ่าน</label>
          <input id="password" name="password" type="password" className="form-control mb-4" autoComplete="current-password" required />
          <button type="submit" className="btn btn-primary w-100" disabled={busy}>
            {busy ? 'กำลังเข้าสู่ระบบ' : 'เข้าสู่ระบบ'}
          </button>
        </form>
      </section>
    </main>
  )
}
