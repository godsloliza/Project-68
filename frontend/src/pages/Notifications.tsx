import { useEffect, useState } from 'react'
import { NoticeLink } from '../components/Bell'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { EmptyState } from '../components/States'
import { markRead } from '../notices'
import { NOTICES_READ, type Notice } from '../report'

export function Notifications() {
  const [version, setVersion] = useState(0)
  useEffect(() => {
    const changed = () => setVersion((n) => n + 1)
    window.addEventListener(NOTICES_READ, changed)
    return () => window.removeEventListener(NOTICES_READ, changed)
  }, [])
  return (
    <>
      <PageHeader title="การแจ้งเตือน" actions={<button type="button" className="btn btn-quiet" onClick={() => markRead()}>อ่านทั้งหมดแล้ว</button>} />
      <PagedList<Notice>
        path="/notifications"
        version={version}
        empty={<EmptyState art="bell" title="ยังไม่มีการแจ้งเตือน">ผลตรวจ งานใหม่ และกำหนดส่งที่ใกล้ถึงจะขึ้นที่นี่</EmptyState>}
      >
        {(items) => <ul className="notices">{items.map((item) => <li key={item.id}><NoticeLink item={item} /></li>)}</ul>}
      </PagedList>
    </>
  )
}
