import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { closeConfirm } from '../alerts'
import { api, ApiError, errorText, SIGNED_OUT, type User } from '../api'
import { AuthContext } from '../auth'
import { ErrorState, Loading } from './States'

const OWNER = 'oj:owner'

/** โค้ดที่เขียนค้างไว้เป็นของบัญชีเดียว คนเดิมกลับมาหลังเซสชันหมดอายุยังได้คืน แต่คนอื่นต้องไม่ได้ */
function claimDrafts(user: User) {
  if (sessionStorage.getItem(OWNER) !== String(user.id)) sessionStorage.clear()
  sessionStorage.setItem(OWNER, String(user.id))
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setShown] = useState<User | null | undefined>(undefined)
  const [error, setError] = useState<string>()
  const shown = useRef<number | null>(null)

  const setUser = useCallback((next: User | null) => {
    if (next) claimDrafts(next)
    if (!next) closeConfirm()
    shown.current = next?.id ?? null
    setShown(next)
  }, [])

  const load = useCallback(() => {
    api<User>('/auth/me').then(setUser, (problem) => {
      if (problem instanceof ApiError && problem.status === 401) setUser(null)
      else setError(errorText(problem))
    })
  }, [setUser])

  useEffect(() => {
    load()
    const signedOut = () => setUser(null)
    // คุกกี้ใช้ร่วมกันทุกแท็บ ถ้าอีกแท็บเปลี่ยนบัญชี หน้าที่ค้างอยู่เป็นของคนก่อน ให้เริ่มใหม่ที่หน้าภาพรวม ถ้าถามไม่ได้ใช้งานต่อตามเดิม
    const back = () => {
      if (document.visibilityState !== 'visible' || shown.current === null) return
      api<User>('/auth/me').then((now) => now.id !== shown.current && window.location.replace('/'), () => {})
    }
    window.addEventListener(SIGNED_OUT, signedOut)
    document.addEventListener('visibilitychange', back)
    return () => {
      window.removeEventListener(SIGNED_OUT, signedOut)
      document.removeEventListener('visibilitychange', back)
    }
  }, [load, setUser])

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
    [user, setUser],
  )

  if (user === undefined) {
    const retry = () => {
      setError(undefined)
      load()
    }
    return <main className="full-page">{error ? <ErrorState message={error} onRetry={retry} /> : <Loading />}</main>
  }
  // เปลี่ยนบัญชีแล้วสร้างทุกหน้าใหม่ ข้อมูลของคนก่อนจึงไม่เหลือบนจอ
  return <AuthContext value={auth}><Fragment key={user?.id ?? 'none'}>{children}</Fragment></AuthContext>
}
