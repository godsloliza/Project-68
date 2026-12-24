import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api'
import { useAuth, useUser } from '../auth'

export function RequireUser() {
  const { user } = useAuth()
  const location = useLocation()
  return user ? <Outlet /> : <Navigate to="/login" replace state={{ from: location.pathname }} />
}

/** ซ่อนหน้าให้ใช้งานสะดวกเท่านั้น สิทธิ์จริงตรวจที่ API ทุกครั้ง */
export function RequireRole({ role }: { role: Role }) {
  return useUser().role === role ? <Outlet /> : <Navigate to="/" replace />
}
