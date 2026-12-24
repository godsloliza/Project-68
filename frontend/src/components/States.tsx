import type { ReactNode } from 'react'

export function Loading() {
  return (
    <div className="state" role="status">
      <span className="spinner-border text-primary" aria-hidden="true" />
      <p>กำลังโหลดข้อมูล</p>
    </div>
  )
}

export function EmptyState({ icon, children }: { icon: string; children: ReactNode }) {
  return (
    <div className="state">
      <i className={`bi ${icon}`} aria-hidden="true" />
      <p>{children}</p>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="state" role="alert">
      <i className="bi bi-exclamation-circle text-danger" aria-hidden="true" />
      <p>{message}</p>
      <button type="button" className="btn btn-outline-primary" onClick={onRetry}>
        ลองใหม่
      </button>
    </div>
  )
}
