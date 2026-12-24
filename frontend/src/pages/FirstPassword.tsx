import { errorText } from '../api'
import { useAuth, useUser } from '../auth'
import { PasswordForm } from '../components/PasswordForm'
import { useTitle } from '../page'
import { useToast } from '../toast'

/** ผู้ใช้ที่ได้รหัสผ่านชั่วคราวต้องผ่านหน้านี้ก่อน API ส่วนอื่นจะปฏิเสธจนกว่าจะตั้งรหัสใหม่ */
export function FirstPassword() {
  const user = useUser()
  const { setUser, logout } = useAuth()
  const toast = useToast()
  useTitle('ตั้งรหัสผ่านใหม่')
  return (
    <main className="full-page">
      <section className="panel narrow">
        <h1>ตั้งรหัสผ่านใหม่</h1>
        <p className="mt-2">คุณกำลังใช้รหัสผ่านชั่วคราวของบัญชี {user.email} กรุณาตั้งรหัสผ่านของคุณเองก่อนใช้งาน</p>
        <PasswordForm
          currentLabel="รหัสผ่านชั่วคราว"
          onChanged={() => {
            setUser({ ...user, must_change_password: false })
            toast('ตั้งรหัสผ่านใหม่แล้ว')
          }}
        />
        <button type="button" className="btn btn-link px-0 mt-3" onClick={() => logout().catch((problem) => toast(errorText(problem)))}>
          ออกจากระบบ
        </button>
      </section>
    </main>
  )
}
