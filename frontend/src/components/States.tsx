import { useContext, type ReactNode } from 'react'
import { Link } from 'react-router'
import type { Role } from '../api'
import { AuthContext, ROLE_NAMES } from '../auth'
import { menuOf } from '../menu'
import { useTitle } from '../page'
import { Art, type ArtName } from './Art'

export function Loading({ lines = 4 }: { lines?: number }) {
  return (
    <div className="skeleton" role="status">
      <span className="visually-hidden">กำลังโหลดข้อมูล</span>
      {Array.from({ length: lines }, (_, line) => <i key={line} />)}
    </div>
  )
}

/** บอกว่าทำไมยังว่าง และทำอะไรต่อได้ */
export function EmptyState({ title, art = 'sheet', children, action }: { title: string; art?: ArtName; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="state">
      <Art name={art} />
      <div>
        <h3>{title}</h3>
        {children && <p>{children}</p>}
        {action && <div className="buttons">{action}</div>}
      </div>
    </div>
  )
}

/** ต่อท้ายรายการสั้น ๆ บอกว่าครบแล้วและทำอะไรต่อได้ */
export const Invite = ({ icon, text, children }: { icon: string; text: string; children?: ReactNode }) => (
  <div className="invite"><i className={`bi ${icon}`} aria-hidden="true" /><p>{text}</p>{children}</div>
)

interface ErrorProps {
  message: string
  status?: number
  onRetry: () => void
}

export function ErrorState({ message, status, onRetry }: ErrorProps) {
  if (status === 404) return <NotFound />
  if (status === 403) return <NoPermission />
  return (
    <div className="state" role="alert">
      <Art name="lost" />
      <div>
        <h3>โหลดข้อมูลไม่สำเร็จ</h3>
        <p>{message}</p>
        <div className="buttons">
          <button type="button" className="btn btn-quiet" onClick={onRetry}>ลองใหม่</button>
        </div>
      </div>
    </div>
  )
}

export const NotFound = () => (
  <Missing art="lost" code="404" title="ไม่พบหน้านี้">
    ที่อยู่อาจพิมพ์ผิด หรือข้อมูลนี้ยังไม่เปิดให้ดู
  </Missing>
)

/** roles คือสิทธิ์ที่เปิดหน้านี้ได้ ไม่ใส่เมื่อหน้านี้เปิดได้ทุกสิทธิ์แต่ข้อมูลเป็นของคนอื่น */
export function NoPermission({ roles }: { roles?: Role[] }) {
  const role = useContext(AuthContext)?.user?.role
  return (
    <Missing art="locked" code="403" title="บัญชีนี้ไม่มีสิทธิ์เปิดหน้านี้">
      {roles && role
        ? `คุณเข้าสู่ระบบเป็น${ROLE_NAMES[role]} หน้านี้เปิดให้เฉพาะ${roles.map((item) => ROLE_NAMES[item]).join('และ')} ไม่มีอะไรเสียหาย เลือกหน้าที่ต้องการต่อได้เลย`
        : 'ข้อมูลนี้ไม่ได้อยู่ในความดูแลของบัญชีคุณ ถ้าคิดว่าควรเข้าได้ ให้ติดต่ออาจารย์หรือผู้ดูแลระบบ'}
    </Missing>
  )
}

function Missing({ art, code, title, children }: { art: ArtName; code: string; title: string; children: string }) {
  useTitle(title)
  const user = useContext(AuthContext)?.user
  return (
    <div className="missing">
      <div className="missing-text" role="alert">
        <Art name={art} />
        <div>
          <div className="code" aria-hidden="true">{code}</div>
          <h1>{title}</h1>
          <p>{children}</p>
          <Link className="btn btn-primary" to="/">กลับไปหน้าภาพรวม</Link>
        </div>
      </div>
      {user && (
        <nav className="missing-links" aria-label="หน้าที่เปิดได้">
          {menuOf(user.role).slice(1).map((item) => <Link key={item.to} to={item.to}><i className={`bi ${item.icon}`} aria-hidden="true" />{item.label}</Link>)}
        </nav>
      )}
    </div>
  )
}
