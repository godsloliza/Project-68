import { createContext, useContext } from 'react'

export const ToastContext = createContext<(text: string) => void>(() => {})

/** แจ้งผลสั้น ๆ หลังทำรายการสำเร็จ ข้อผิดพลาดให้แสดงในฟอร์มแทน */
export const useToast = () => useContext(ToastContext)
