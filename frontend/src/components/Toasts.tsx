import { useCallback, useState, type ReactNode } from 'react'
import { ToastContext } from '../toast'

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<{ id: number; text: string }[]>([])
  const show = useCallback((text: string) => {
    const id = Date.now() + Math.random()
    setToasts((all) => [...all, { id, text }])
    setTimeout(() => setToasts((all) => all.filter((toast) => toast.id !== id)), 5000)
  }, [])

  return (
    <ToastContext value={show}>
      {children}
      <div className="toasts" role="status">
        {toasts.map((toast) => (
          <p key={toast.id}>
            <i className="bi bi-check-circle" aria-hidden="true" /> {toast.text}
          </p>
        ))}
      </div>
    </ToastContext>
  )
}
