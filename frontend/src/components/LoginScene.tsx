import type { CSSProperties } from 'react'

const CODE = [
  { id: 'note', line: <span className="c"># โจทย์: หาผลบวกของเลขสองจำนวน</span> },
  { id: 'def', line: <><span className="k">def</span> <span className="f">add</span>(a, b):</> },
  { id: 'return', line: <>{'    '}<span className="k">return</span> a + b</> },
  { id: 'gap', line: ' ' },
  { id: 'read', line: <>a, b = <span className="f">map</span>(<span className="f">int</span>, <span className="f">input</span>().split())</> },
  { id: 'print', line: <><span className="f">print</span>(add(a, b))</> },
]
const TESTS = [['3 4', '7'], ['10 5', '15'], ['-5 5', '0']]

/** ภาพประกอบหน้าเข้าสู่ระบบ: โค้ดหนึ่งไฟล์ถูกอ่านทีละบรรทัด แล้วผ่านชุดทดสอบทีละชุด เล่นครั้งเดียวแล้วค้างที่ผลลัพธ์ */
export function LoginScene() {
  return (
    <div className="scene" aria-hidden="true">
      <div className="scene-editor">
        <div className="scene-bar"><i className="bi bi-filetype-py" /> main.py</div>
        <ol>
          {CODE.map(({ id, line }, index) => <li key={id} style={{ '--i': index } as CSSProperties}><code>{line}</code></li>)}
        </ol>
        <div className="scene-scan" />
      </div>
      <ul className="scene-tests">
        {TESTS.map(([input, output], index) => (
          <li key={input} style={{ '--i': index } as CSSProperties}>
            <span>ชุดที่ {index + 1}</span>
            <code>{input}</code><i className="bi bi-chevron-right" /><code>{output}</code>
            <b><i className="bi bi-check-lg" /> ผ่าน</b>
          </li>
        ))}
      </ul>
    </div>
  )
}
