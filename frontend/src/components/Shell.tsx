import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { closeConfirm, toast } from '../alerts'
import { errorText, type Judge, type Role } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'
import { watchHeight } from '../motion'
import { CrumbHost } from '../page'
import { useApi } from '../useApi'
import { Bell } from './Bell'
import { DemoMark } from './DemoMark'
import { Menu } from './Menu'

const MENU: { to: string; label: string; icon: string; roles?: Role[] }[] = [
  { to: '/', label: 'ภาพรวม', icon: 'bi-house' },
  { to: '/assignments', label: 'งาน', icon: 'bi-file-earmark-code' },
  { to: '/submissions', label: 'การส่ง', icon: 'bi-send' },
  { to: '/courses', label: 'รายวิชา', icon: 'bi-journals' },
  { to: '/reports', label: 'รายงาน', icon: 'bi-bar-chart' },
  { to: '/users', label: 'ผู้ใช้', icon: 'bi-people', roles: ['admin'] },
  { to: '/audit-logs', label: 'บันทึกการใช้งาน', icon: 'bi-clock-history', roles: ['admin'] },
  { to: '/settings', label: 'ตั้งค่าระบบ', icon: 'bi-sliders', roles: ['admin'] },
]

/** ตัวอักษรแรกที่ไม่ใช่สระหน้า เช่น "เมฆ" ได้ "ม" */
const initial = (name: string) => [...name].find((letter) => !'เแโใไ'.includes(letter)) ?? ''

function JudgeLight() {
  const { data, reload } = useApi<Judge>('/judge')
  const { pathname } = useLocation()
  useEffect(reload, [pathname, reload])
  if (!data) return null
  return (
    <span className={data.online ? 'judge-light on' : 'judge-light'}>
      <i className={`bi ${data.online ? 'bi-cpu' : 'bi-pause-circle'}`} aria-hidden="true" />
      {data.online ? 'ตัวตรวจพร้อม' : 'ตัวตรวจหยุดอยู่'}
    </span>
  )
}

export function Shell() {
  const user = useUser()
  const { logout } = useAuth()
  const { pathname } = useLocation()
  const [openAt, setOpenAt] = useState<string | null>(null)
  const [crumbHost, setCrumbHost] = useState<HTMLElement | null>(null)
  const content = useRef<HTMLElement>(null)
  const previous = useRef(pathname)
  const items = MENU.filter((item) => !item.roles || item.roles.includes(user.role))
  const place = pathname.startsWith('/similarity/') ? '/assignments' : pathname // หน้าความคล้ายเป็นส่วนหนึ่งของงาน
  const current = items.findIndex((item) => (item.to === '/' ? place === '/' : place === item.to || place.startsWith(`${item.to}/`)))
  const open = openAt === pathname // เปลี่ยนหน้าแล้วเมนูบนมือถือปิดเอง

  useEffect(() => watchHeight(content.current!), [])
  useEffect(() => closeConfirm, [pathname]) // คำถามของหน้าเดิมไม่ควรค้างอยู่บนหน้าใหม่

  // เปลี่ยนหน้าแล้วเริ่มอ่านจากต้นหน้า ทั้งสายตาและโปรแกรมอ่านจอ
  useEffect(() => {
    if (previous.current === pathname) return
    previous.current = pathname
    window.scrollTo({ top: 0, behavior: 'instant' }) // Bootstrap ตั้งให้ทั้งหน้าเลื่อนแบบนุ่ม ซึ่งไม่เหมาะกับการเปลี่ยนหน้า
    content.current?.focus({ preventScroll: true })
  }, [pathname])

  useEffect(() => {
    if (!open) return
    const close = (event: KeyboardEvent) => event.key === 'Escape' && setOpenAt(null)
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [open])

  return (
    <div className="shell">
      <a className="visually-hidden-focusable skip-link" href="#content">ข้ามไปที่เนื้อหา</a>
      <aside id="sidebar" className={open ? 'sidebar open' : 'sidebar'}>
        <div className="brand"><img src="/favicon.svg" alt="" /> ระบบตรวจโค้ด</div>
        <nav aria-label="เมนูหลัก">
          {current >= 0 && <span className="here" style={{ '--i': current } as CSSProperties} aria-hidden="true" />}
          {items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={item === items[current] ? 'active' : undefined}
              onClick={(event) => {
                // คลิกด้วยเมาส์ไม่ต้องคง focus ไว้ ไม่งั้นกรอบ focus จะขึ้นเมื่อกดแป้นใดก็ตาม
                if (event.detail > 0) event.currentTarget.blur()
                setOpenAt(null)
              }}
            >
              <i className={`bi ${item.icon}`} aria-hidden="true" />
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      {open && <div className="backdrop" onClick={() => setOpenAt(null)} />}

      <div className="main">
        <header className="topbar">
          <button
            type="button"
            className="btn menu-button"
            aria-label={open ? 'ปิดเมนู' : 'เปิดเมนู'}
            aria-controls="sidebar"
            aria-expanded={open}
            onClick={() => setOpenAt(open ? null : pathname)}
          >
            <i className="bi bi-list" aria-hidden="true" />
          </button>
          <nav className="crumbs" aria-label="ตำแหน่งปัจจุบัน" ref={setCrumbHost} />
          <DemoMark />
          <JudgeLight />
          <Bell />
          <Menu
            className="user-button"
            button={
              <>
                <span className="avatar" aria-hidden="true">{initial(user.full_name)}</span>
                <span>
                  <span className="visually-hidden">บัญชีของ </span>
                  <span className="name">{user.full_name}</span>
                  <span className="role">{ROLE_NAMES[user.role]}</span>
                </span>
                <i className="bi bi-chevron-down" aria-hidden="true" />
              </>
            }
          >
            <Link to="/profile">บัญชีของฉัน</Link>
            <button type="button" onClick={() => logout().catch((problem) => toast(errorText(problem), 'error'))}>ออกจากระบบ</button>
          </Menu>
        </header>
        <main id="content" tabIndex={-1} ref={content}>
          <CrumbHost value={crumbHost}>
            <Outlet />
          </CrumbHost>
        </main>
      </div>
    </div>
  )
}
