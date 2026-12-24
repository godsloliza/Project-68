import { useState, type FormEvent } from 'react'
import { api, errorText } from '../api'
import { Field } from './Field'

function check(next: string, repeat: string): string | null {
  if (next.length < 8) return 'รหัสผ่านใหม่ต้องยาวอย่างน้อย 8 ตัวอักษร'
  if (new TextEncoder().encode(next).length > 72) {
    return 'รหัสผ่านใหม่ยาวเกินไป ใช้ได้ไม่เกิน 72 ตัวอักษรอังกฤษ หรือ 24 ตัวอักษรไทย'
  }
  return next === repeat ? null : 'รหัสผ่านใหม่ทั้งสองช่องไม่ตรงกัน'
}

export function PasswordForm({ currentLabel, onChanged }: { currentLabel: string; onChanged: () => void }) {
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form)) as Record<string, string>
    const problem = check(values.new_password, values.repeat)
    setError(problem)
    if (problem) return
    setBusy(true)
    try {
      const { current_password, new_password } = values
      await api('/auth/password', { method: 'POST', body: { current_password, new_password } })
      form.reset()
      onChanged()
    } catch (failure) {
      setError(errorText(failure))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit}>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <Field label={currentLabel} name="current_password" type="password" autoComplete="current-password" required />
      <Field label="รหัสผ่านใหม่" help="อย่างน้อย 8 ตัวอักษร" name="new_password" type="password" autoComplete="new-password" required />
      <Field label="รหัสผ่านใหม่อีกครั้ง" name="repeat" type="password" autoComplete="new-password" required />
      <button type="submit" className="btn btn-primary" disabled={busy}>เปลี่ยนรหัสผ่าน</button>
    </form>
  )
}
