import { useEffect } from 'react'
import { Link, useLocation } from 'react-router'
import { markRead, view } from '../notices'
import { NOTICES_READ, type Notice, type Notices } from '../report'
import { dateTime } from '../time'
import { useApi } from '../useApi'
import { Menu } from './Menu'

const EVERY = 60_000

export function Bell() {
  const { data, reload } = useApi<Notices>('/notifications?limit=6')
  const { pathname } = useLocation()
  useEffect(reload, [pathname, reload])
  useEffect(() => {
    const look = () => !document.hidden && reload()
    const timer = setInterval(look, EVERY)
    window.addEventListener(NOTICES_READ, reload)
    document.addEventListener('visibilitychange', look)
    return () => {
      clearInterval(timer)
      window.removeEventListener(NOTICES_READ, reload)
      document.removeEventListener('visibilitychange', look)
    }
  }, [reload])
  const unread = data?.unread ?? 0
  return (
    <Menu
      className="bell"
      label={unread ? `การแจ้งเตือน ยังไม่อ่าน ${unread} รายการ` : 'การแจ้งเตือน'}
      button={<><i className="bi bi-bell" aria-hidden="true" />{unread > 0 && <span className="bell-count" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>}</>}
    >
      <div className="bell-list">
        {data?.items.length ? <ul>{data.items.map((item) => <li key={item.id}><NoticeLink item={item} /></li>)}</ul> : <p>ยังไม่มีการแจ้งเตือน</p>}
        <div className="bell-foot">
          <Link to="/notifications">ดูทั้งหมด</Link>
          {unread > 0 && <button type="button" onClick={() => markRead()}>อ่านทั้งหมดแล้ว</button>}
        </div>
      </div>
    </Menu>
  )
}

export function NoticeLink({ item }: { item: Notice }) {
  const { title, detail, icon, to } = view(item)
  return (
    <Link className={item.read_at ? 'notice' : 'notice unread'} to={to} onClick={() => !item.read_at && markRead(item.id)}>
      <i className={`bi ${icon}`} aria-hidden="true" />
      <span>
        <b>{title}{!item.read_at && <span className="visually-hidden"> ยังไม่อ่าน</span>}</b>
        <span>{detail}</span>
        <small>{dateTime(item.created_at)}</small>
      </span>
    </Link>
  )
}
