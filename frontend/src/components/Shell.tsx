import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import { errorText, type Role } from '../api'
import { ROLE_NAMES, useAuth, useUser } from '../auth'

const MENU: { to: string; label: string; icon: string; roles?: Role[] }[] = [
  { to: '/', label: 'ภาพรวม', icon: 'bi-grid' },
  { to: '/users', label: 'ผู้ใช้', icon: 'bi-people', roles: ['admin'] },
  { to: '/courses', label: 'รายวิชา', icon: 'bi-journal-code' },
  { to: '/audit-logs', label: 'บันทึกการใช้งาน', icon: 'bi-journal-text', roles: ['admin'] },
  { to: '/profile', label: 'บัญชีของฉัน', icon: 'bi-person' },
]

export function Shell() {
  const user = useUser()
  const { logout } = useAuth()
  const { pathname } = useLocation()
  const [openAt, setOpenAt] = useState<string | null>(null)
  const [error, setError] = useState<string>()
  const open = openAt === pathname // เปลี่ยนหน้าแล้วเมนูบนมือถือปิดเอง

  useEffect(() => {
    if (!open) return
    const close = (event: KeyboardEvent) => event.key === 'Escape' && setOpenAt(null)
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [open])

  return (
    <div className="shell">
      <a className="visually-hidden-focusable skip-link" href="#content">
        ข้ามไปที่เนื้อหา
      </a>
      <aside id="sidebar" className={open ? 'sidebar open' : 'sidebar'}>
        <p className="brand">ระบบตรวจโค้ด</p>
        <nav aria-label="เมนูหลัก">
          {MENU.filter((item) => !item.roles || item.roles.includes(user.role)).map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={(event) => {
                // คลิกด้วยเมาส์ไม่ต้องคง focus ไว้ ไม่งั้นกรอบสีส้มจะขึ้นเมื่อกดแป้นใดก็ตาม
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
          <div className="who">
            <span className="name">{user.full_name}</span>
            <span className="role">{ROLE_NAMES[user.role]}</span>
          </div>
          <button
            type="button"
            className="btn btn-outline-secondary btn-sm"
            onClick={() => logout().catch((problem) => setError(errorText(problem)))}
          >
            ออกจากระบบ
          </button>
        </header>
        <main id="content" tabIndex={-1}>
          {error && <div className="alert alert-danger" role="alert">{error}</div>}
          <Outlet />
        </main>
      </div>
    </div>
  )
}
