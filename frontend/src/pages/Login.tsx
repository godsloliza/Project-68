import { useState, type FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router'
import { api, errorText, type User } from '../api'
import { useAuth } from '../auth'
import { useTitle } from '../page'

const LINES = Array.from({ length: 60 }, (_, line) => line + 1).join('\n')

export function Login() {
  useTitle('เข้าสู่ระบบ')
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
        <pre className="login-lines" aria-hidden="true">{LINES}</pre>
        <h1>ระบบตรวจโค้ด</h1>
        <p>ส่งงานเขียนโปรแกรม ติดตามกำหนดส่ง และย้อนดูโค้ดทุกครั้งที่ส่ง สำหรับรายวิชาที่ใช้ Python, C, C++, Java และ C#</p>
        <pre className="sample">
          <span className="c"># ตัวอย่างโจทย์: หาผลบวกของเลขสองจำนวน</span>{'\n'}
          a, b = <span className="k">map</span>(<span className="k">int</span>, <span className="k">input</span>().split()){'\n'}
          <span className="k">print</span>(a + b)
        </pre>
        <dl className="sample-io">
          <dt>ข้อมูลเข้า</dt>
          <dd>3 4</dd>
          <dt>ผลลัพธ์ที่ถูกต้อง</dt>
          <dd>7</dd>
        </dl>
      </section>
      <section className="login-form">
        <form onSubmit={submit}>
          <h2>เข้าสู่ระบบ</h2>
          <p>ใช้อีเมลและรหัสผ่านที่ได้จากผู้ดูแลระบบ</p>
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
