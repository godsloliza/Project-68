import { useEffect, useState } from 'react'
import { api, errorText, type Assignment, type Language, type TestCase, type Trial } from '../api'
import { useUser } from '../auth'
import { hasChecker } from '../judging'
import { LANGUAGES } from '../languages'
import { dateTimeSeconds } from '../time'
import { useApi } from '../useApi'
import { usePoll } from '../usePoll'
import { Badge, ResultBadge } from './Badge'
import { CheckProgress, CheckResults } from './CheckView'
import { SourceInput } from './SourceInput'
import { ErrorState, Loading } from './States'

const unfinished = (trial?: Trial | null) => !!trial && !['done', 'failed'].includes(trial.check.status)

/** ผู้สอนรันเฉลยกับ test case ของงาน เพื่อพบ test case ที่ผิดก่อนนักศึกษา */
export function TrialRun({ assignment, cases }: { assignment: Assignment; cases: TestCase[] }) {
  const user = useUser()
  const path = `/assignments/${assignment.id}/trial`
  const { data: trial, error, loading, retry, reload } = useApi<Trial | null>(path)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string>()
  const languages = assignment.allowed_languages.filter(hasChecker)
  const waiting = unfinished(trial)
  usePoll(waiting, reload)
  useEffect(reload, [cases, reload]) // แก้ test case แล้วผลเดิมอาจไม่ล่าสุด

  async function run(language: Language, files: File[]) {
    const body = new FormData()
    body.set('language', language)
    for (const file of files) body.append('files', file)
    setBusy(true)
    setProblem(undefined)
    try {
      await api<Trial>(path, { method: 'POST', body })
      reload()
    } catch (failure) {
      setProblem(errorText(failure))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="block" aria-labelledby="trial-title">
      <h2 id="trial-title">ทดลองรันด้วยเฉลย</h2>
      <p>เฉลยควรผ่านทุกชุด ถ้าไม่ผ่านแปลว่า test case หรือขีดจำกัดเวลาอาจผิด การทดลองไม่นับเป็นการส่งและนักศึกษาไม่เห็น</p>
      {languages.length === 0 ? <p className="problem">ยังไม่มีตัวตรวจของภาษาที่งานนี้รับ</p>
        : cases.length === 0 ? <p className="problem">เพิ่ม test case อย่างน้อยหนึ่งชุดก่อน</p> : (
          <>
            {problem && <div className="alert alert-danger" role="alert">{problem}</div>}
            <SourceInput languages={languages} draftKey={`oj:draft:${user.id}:trial-${assignment.id}`} submitLabel="ทดลองรัน" secondary busy={busy || waiting} onReady={run} />
          </>
        )}
      {error ? <ErrorState message={error} onRetry={retry} /> : loading ? <Loading lines={2} /> : trial && (
        <div className="block mt-4">
          <div className="case-head trial-head">
            <h3>ผลทดลองล่าสุด</h3>
            {!waiting && <ResultBadge status={trial.check.status === 'failed' ? 'system_error' : trial.check.verdict!} />}
            {trial.check.outdated && !waiting && <Badge tone="warn" icon="bi-arrow-repeat">test case เปลี่ยนหลังทดลอง</Badge>}
            <span>{LANGUAGES[trial.language].name}</span>
            <span>{dateTimeSeconds(trial.created_at)}</span>
          </div>
          {waiting ? <CheckProgress check={trial.check} language={trial.language} /> : <CheckResults key={trial.id} check={trial.check} timeLimitMs={assignment.time_limit_ms} />}
        </div>
      )}
    </section>
  )
}
