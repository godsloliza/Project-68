import { lazy, Suspense, type ComponentProps } from 'react'
import { Loading } from './States'

const CodeEditor = lazy(() => import('./CodeEditor'))

/** โหลดตัวแก้ไขโค้ดเมื่อเปิดหน้าที่ใช้จริงเท่านั้น */
export function Code(props: ComponentProps<typeof CodeEditor>) {
  return (
    <Suspense fallback={<Loading lines={8} />}>
      <CodeEditor {...props} />
    </Suspense>
  )
}
