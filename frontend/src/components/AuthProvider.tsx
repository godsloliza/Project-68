import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, ApiError, errorText, SIGNED_OUT, type User } from '../api'
import { AuthContext } from '../auth'
import { ErrorState, Loading } from './States'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const [error, setError] = useState<string>()

  const load = useCallback(() => {
    api<User>('/auth/me').then(setUser, (problem) => {
      if (problem instanceof ApiError && problem.status === 401) setUser(null)
      else setError(errorText(problem))
    })
  }, [])

  useEffect(() => {
    load()
    const signedOut = () => setUser(null)
    window.addEventListener(SIGNED_OUT, signedOut)
    return () => window.removeEventListener(SIGNED_OUT, signedOut)
  }, [load])

  const auth = useMemo(
    () => ({
      user: user ?? null,
      setUser,
      logout: async () => {
        await api('/auth/logout', { method: 'POST' })
        sessionStorage.clear() // โค้ดที่เขียนค้างไว้ต้องไม่ตกไปถึงผู้ใช้คนถัดไป
        setUser(null)
      },
    }),
    [user],
  )

  if (user === undefined) {
    const retry = () => {
      setError(undefined)
      load()
    }
    return <main className="full-page">{error ? <ErrorState message={error} onRetry={retry} /> : <Loading />}</main>
  }
  return <AuthContext value={auth}>{children}</AuthContext>
}
