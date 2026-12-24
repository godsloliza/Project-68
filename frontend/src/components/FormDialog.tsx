import { useId, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { errorText } from '../api'

interface Props {
  title: string
  submitLabel: string
  cancelLabel?: string
  danger?: boolean
  wide?: boolean
  /** ปิดหน้าต่างเองเมื่อทำสำเร็จ ถ้าเกิดข้อผิดพลาดหน้าต่างจะค้างไว้พร้อมข้อความ */
  onSubmit: (values: Record<string, string>) => Promise<unknown>
  onClose: () => void
  children: ReactNode
}

/** หน้าต่างฟอร์มสั้นและหน้าต่างยืนยัน ใช้ <dialog> ของเบราว์เซอร์ซึ่งดูแล focus และปุ่ม Esc ให้ */
export function FormDialog({ title, submitLabel, cancelLabel = 'ยกเลิก', danger, wide, onSubmit, onClose, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  useLayoutEffect(() => {
    const element = dialog.current
    element?.showModal()
    // หน้าต่างที่เลื่อนได้รับ focus เองทั้งกรอบ จึงย้ายไปช่องแรก ถ้าไม่มีช่องให้กรอกจะเป็นปุ่มยกเลิก
    element?.querySelector<HTMLElement>('.field :is(input, textarea, select), .dialog-actions button')?.focus()
    return () => element?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>
    setBusy(true)
    setError(undefined)
    try {
      await onSubmit(values)
      onClose()
    } catch (problem) {
      setError(errorText(problem))
      setBusy(false)
    }
  }

  return (
    <dialog
      ref={dialog}
      className={wide ? 'dialog wide' : 'dialog'}
      aria-labelledby={titleId}
      onCancel={(event) => busy && event.preventDefault()}
      onClose={() => dialog.current?.open || onClose()}
    >
      <form onSubmit={submit}>
        <h2 id={titleId}>{title}</h2>
        {error && <div className="alert alert-danger" role="alert">{error}</div>}
        {children}
        <div className="dialog-actions">
          <button type="button" className="btn btn-quiet" disabled={busy} onClick={onClose}>{cancelLabel}</button>
          <button type="submit" className={`btn ${danger ? 'btn-danger' : 'btn-primary'}`} disabled={busy}>{submitLabel}</button>
        </div>
      </form>
    </dialog>
  )
}
