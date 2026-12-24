import { useEffect, useRef, useState, type ReactNode } from 'react'

interface Props {
  /** ใส่เมื่อปุ่มมีแต่ไอคอน */
  label?: string
  className: string
  button: ReactNode
  children: ReactNode
}

/** ปุ่มที่เปิดรายการคำสั่ง ปิดเมื่อเลือก คลิกที่อื่น กด Esc หรือ focus ออกไป เลือกแล้ว focus กลับมาที่ปุ่ม หน้าต่างที่เปิดต่อจึงคืน focus ได้ถูกที่ */
export function Menu({ label, className, button, children }: Props) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])

  return (
    <div
      ref={root}
      className="menu"
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || !open) return
        setOpen(false)
        toggle.current?.focus()
      }}
      onBlur={(event) => {
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(false)
      }}
    >
      <button ref={toggle} type="button" className={className} aria-label={label} aria-expanded={open} onClick={() => setOpen(!open)}>
        {button}
      </button>
      {open && <div className="menu-list" onClickCapture={() => toggle.current?.focus()} onClick={() => setOpen(false)}>{children}</div>}
    </div>
  )
}

export function RowMenu({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Menu label={label} className="btn btn-quiet btn-sm" button={<i className="bi bi-three-dots m-0" aria-hidden="true" />}>
      {children}
    </Menu>
  )
}
