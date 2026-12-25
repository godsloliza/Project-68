import { Link, useSearchParams } from 'react-router'
import { TabLine } from './Motion'

export interface Tab {
  value: string
  label: string
  icon: string
  count?: number
}

/** เลื่อนแถบแท็บให้เห็นแท็บที่เลือก โดยไม่ขยับทั้งหน้า */
const reveal = (tab: HTMLElement | null) => {
  if (tab?.parentElement) tab.parentElement.scrollLeft = tab.offsetLeft - (tab.parentElement.clientWidth - tab.offsetWidth) / 2
}

/** แท็บที่จำไว้ใน URL ตัวกรองอื่นยังอยู่เมื่อเปลี่ยนแท็บ ยกเว้นเมื่อสั่ง alone */
export function Tabs({ label, name, active, items, alone }: { label: string; name: string; active: string; items: Tab[]; alone?: boolean }) {
  const [params] = useSearchParams()
  return (
    <nav className="tabs" aria-label={label}>
      {items.map(({ value, label: text, icon, count }) => {
        const to = new URLSearchParams(alone ? undefined : params)
        if (value || alone) to.set(name, value)
        else to.delete(name)
        const on = active === value
        return (
          <Link key={value} to={`?${to}`} replace aria-current={on ? 'page' : undefined} ref={on ? reveal : undefined} onFocus={({ currentTarget: tab }) => { if (tab.matches(':focus-visible')) reveal(tab) }}>
            {on && <TabLine group={name} active={value} />}
            <i className={`bi ${icon}`} aria-hidden="true" />
            <span>{text}</span>
            {count !== undefined && <b className="tab-count"><span className="visually-hidden"> จำนวน </span>{count.toLocaleString('th-TH')}</b>}
          </Link>
        )
      })}
    </nav>
  )
}
