import { useContext, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router'
import { CrumbHost, useTitle } from '../page'

interface Props {
  title: string
  badge?: ReactNode
  description?: ReactNode
  /** หน้าก่อนหน้าในลำดับชั้น ไม่รวมหน้านี้ */
  crumbs?: { to: string; label: string }[]
  /** ปุ่มหลักหนึ่งปุ่ม ส่วนที่เหลือเป็นปุ่มรอง */
  actions?: ReactNode
}

export function PageHeader({ title, badge, description, crumbs = [], actions }: Props) {
  const host = useContext(CrumbHost)
  useTitle(title)
  return (
    <>
      {host &&
        createPortal(
          <ol>
            {crumbs.map((crumb) => (
              <li key={crumb.to}><Link to={crumb.to}>{crumb.label}</Link></li>
            ))}
            <li aria-current="page">{title}</li>
          </ol>,
          host,
        )}
      <header className="page-head">
        <div className="titles">
          <h1>{title} {badge}</h1>
          {description && <p>{description}</p>}
        </div>
        {actions && <div className="buttons">{actions}</div>}
      </header>
    </>
  )
}
