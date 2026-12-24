import { createContext, useEffect } from 'react'

/** ที่วางเส้นทางหน้าในแถบบน */
export const CrumbHost = createContext<HTMLElement | null>(null)

export function useTitle(title: string) {
  useEffect(() => {
    document.title = `${title} - ระบบตรวจโค้ด`
  }, [title])
}
