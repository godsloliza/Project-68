import { createContext, useContext } from 'react'
import type { User } from './api'

export interface Auth {
  user: User | null
  setUser: (user: User | null) => void
  logout: () => Promise<void>
}

export const AuthContext = createContext<Auth | null>(null)

export function useAuth(): Auth {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside AuthProvider')
  return auth
}

/** ใช้ในหน้าที่อยู่หลัง RequireUser ซึ่งมีผู้ใช้เสมอ */
export function useUser(): User {
  const { user } = useAuth()
  if (!user) throw new Error('useUser must be used on a signed-in page')
  return user
}

export const ROLE_NAMES = { student: 'นักศึกษา', teacher: 'อาจารย์', admin: 'ผู้ดูแลระบบ' } as const
