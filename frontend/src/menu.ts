import type { Role } from './api'

export const MENU: { to: string; label: string; icon: string; roles?: Role[] }[] = [
  { to: '/', label: 'ภาพรวม', icon: 'bi-house' },
  { to: '/assignments', label: 'งาน', icon: 'bi-file-earmark-code' },
  { to: '/submissions', label: 'การส่ง', icon: 'bi-send' },
  { to: '/courses', label: 'รายวิชา', icon: 'bi-journals' },
  { to: '/reports', label: 'รายงาน', icon: 'bi-bar-chart' },
  { to: '/users', label: 'ผู้ใช้', icon: 'bi-people', roles: ['admin'] },
  { to: '/audit-logs', label: 'บันทึกการใช้งาน', icon: 'bi-clock-history', roles: ['admin'] },
  { to: '/settings', label: 'ตั้งค่าระบบ', icon: 'bi-sliders', roles: ['admin'] },
]

export const menuOf = (role: Role) => MENU.filter((item) => !item.roles || item.roles.includes(role))
