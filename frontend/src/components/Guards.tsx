import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api'
import { useAuth, useUser } from '../auth'
import { FirstPassword } from '../pages/FirstPassword'
import { NoPermission } from './States'

export function RequireUser() {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return user.must_change_password ? <FirstPassword /> : <Outlet />
}

/** ซ่อนหน้าให้ใช้งานสะดวกเท่านั้น สิทธิ์จริงตรวจที่ API ทุกครั้ง */
export function RequireRole({ roles }: { roles: Role[] }) {
  return roles.includes(useUser().role) ? <Outlet /> : <NoPermission />
}
