import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useTitle } from '../page'

export function Loading({ lines = 4 }: { lines?: number }) {
  return (
    <div className="skeleton" role="status">
      <span className="visually-hidden">กำลังโหลดข้อมูล</span>
      {Array.from({ length: lines }, (_, line) => <i key={line} />)}
    </div>
  )
}

/** บอกว่าทำไมยังว่าง และทำอะไรต่อได้ */
export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="state">
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action && <div className="buttons">{action}</div>}
    </div>
  )
}

interface ErrorProps {
  message: string
  status?: number
  onRetry: () => void
}

export function ErrorState({ message, status, onRetry }: ErrorProps) {
  if (status === 404) return <NotFound />
  if (status === 403) return <NoPermission />
  return (
    <div className="state" role="alert">
      <h3>โหลดข้อมูลไม่สำเร็จ</h3>
      <p>{message}</p>
      <div className="buttons">
        <button type="button" className="btn btn-quiet" onClick={onRetry}>ลองใหม่</button>
      </div>
    </div>
  )
}

export const NotFound = () => (
  <Missing code="404" title="ไม่พบหน้านี้">
    ที่อยู่อาจพิมพ์ผิด หรือข้อมูลนี้ยังไม่เปิดให้ดู
  </Missing>
)

export const NoPermission = () => (
  <Missing code="403" title="บัญชีนี้ไม่มีสิทธิ์เปิดหน้านี้">
    ถ้าคิดว่าควรเข้าได้ ให้ติดต่อผู้สอนหรือผู้ดูแลระบบ
  </Missing>
)

function Missing({ code, title, children }: { code: string; title: string; children: string }) {
  useTitle(title)
  return (
    <div className="missing" role="alert">
      <div className="code" aria-hidden="true">{code}</div>
      <h1>{title}</h1>
      <p>{children}</p>
      <Link className="btn btn-primary" to="/">กลับไปหน้าภาพรวม</Link>
    </div>
  )
}
