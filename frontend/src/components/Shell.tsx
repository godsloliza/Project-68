import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { errorText, type Role } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'
import { CrumbHost } from '../page'
import { useToast } from '../toast'
import { Menu } from './Menu'

const MENU: { to: string; label: string; icon: string; roles?: Role[] }[] = [
  { to: '/', label: 'ภาพรวม', icon: 'bi-house' },
  { to: '/assignments', label: 'งาน', icon: 'bi-file-earmark-code' },
  { to: '/submissions', label: 'การส่ง', icon: 'bi-send' },
  { to: '/courses', label: 'รายวิชา', icon: 'bi-journals' },
  { to: '/users', label: 'ผู้ใช้', icon: 'bi-people', roles: ['admin'] },
  { to: '/audit-logs', label: 'บันทึกการใช้งาน', icon: 'bi-clock-history', roles: ['admin'] },
]

export function Shell() {
  const user = useUser()
  const { logout } = useAuth()
  const toast = useToast()
  const { pathname } = useLocation()
  const [openAt, setOpenAt] = useState<string | null>(null)
  const [crumbHost, setCrumbHost] = useState<HTMLElement | null>(null)
  const content = useRef<HTMLElement>(null)
  const previous = useRef(pathname)
  const open = openAt === pathname // เปลี่ยนหน้าแล้วเมนูบนมือถือปิดเอง

  // เปลี่ยนหน้าแล้วเริ่มอ่านจากต้นหน้า ทั้งสายตาและโปรแกรมอ่านจอ
  useEffect(() => {
    if (previous.current === pathname) return
    previous.current = pathname
    window.scrollTo(0, 0)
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
          {MENU.filter((item) => !item.roles || item.roles.includes(user.role)).map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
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
          <Menu
            className="user-button"
            button={
              <>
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
            <button type="button" onClick={() => logout().catch((problem) => toast(errorText(problem)))}>ออกจากระบบ</button>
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
