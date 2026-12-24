import { Link } from 'react-router'
import type { Submission } from '../api'
import { useUser } from '../auth'
import { PageHeader } from '../components/PageHeader'
import { PagedList } from '../components/PagedList'
import { EmptyState } from '../components/States'
import { SubmissionLedger } from '../components/SubmissionLedger'
import { isPending } from '../judging'

export function Submissions() {
  const student = useUser().role === 'student'
  return (
    <>
      <PageHeader title={student ? 'ประวัติการส่ง' : 'การส่งล่าสุด'} description={student ? 'โค้ดทุกครั้งที่เคยส่ง เรียงจากล่าสุด' : 'โค้ดจากนักศึกษาในกลุ่มที่คุณดูแล เรียงจากล่าสุด'} />
      <PagedList<Submission>
        path="/submissions"
        pending={isPending}
        empty={
          <EmptyState title={student ? 'ยังไม่เคยส่งโค้ด' : 'ยังไม่มีการส่ง'} action={<Link className="btn btn-primary" to="/assignments">ไปหน้างาน</Link>}>
            {student ? 'เปิดงานที่ต้องส่ง แล้วกดส่งโค้ด' : 'โค้ดจะขึ้นที่นี่เมื่อนักศึกษาเริ่มส่งงาน'}
          </EmptyState>
        }
      >
        {(items) => <SubmissionLedger items={items} showStudent={!student} />}
      </PagedList>
    </>
  )
}
