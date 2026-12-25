import * as m from 'motion/react-m'
import { useState } from 'react'
import { confirm, toast } from '../alerts'
import { api, ApiError, type TestCase } from '../api'
import { Badge } from './Badge'
import { Area, Field, Select } from './Field'
import { FormDialog } from './FormDialog'
import { RowMenu } from './Menu'
import { EmptyState } from './States'

const COMPARE = {
  trim: 'ไม่สนใจช่องว่างท้ายบรรทัด',
  exact: 'ต้องตรงทุกตัวอักษร',
  numeric: 'เทียบเป็นตัวเลข',
}

export function CaseData({ input, output }: { input: string; output: string }) {
  return (
    <div className="case-data">
      <div><h4>ข้อมูลเข้า</h4><pre tabIndex={0} aria-label="ข้อมูลเข้า">{input || '(ไม่มี)'}</pre></div>
      <div><h4>ผลลัพธ์ที่ถูกต้อง</h4><pre tabIndex={0} aria-label="ผลลัพธ์ที่ถูกต้อง">{output || '(ไม่มี)'}</pre></div>
    </div>
  )
}

interface Props {
  assignmentId: number
  cases: TestCase[]
  canEdit: boolean
  onChanged: () => void
}

export function TestCases({ assignmentId, cases, canEdit, onChanged }: Props) {
  const [editing, setEditing] = useState<TestCase | 'new' | null>(null)
  const [moving, setMoving] = useState(false)
  const path = `/assignments/${assignmentId}/test-cases`
  const order = cases.map((item) => item.id).join() // ขยับเฉพาะเมื่อลำดับเปลี่ยน
  const total = cases.reduce((sum, item) => sum + item.weight, 0)

  async function save(values: Record<string, string>) {
    const numeric = values.compare_mode === 'numeric'
    const tolerance = Number(values.tolerance)
    if (numeric && !(tolerance > 0)) throw new ApiError(0, 'กรอกค่าคลาดเคลื่อนที่มากกว่า 0 เช่น 0.001')
    const body = {
      input_data: values.input_data,
      expected_output: values.expected_output,
      is_hidden: values.visibility === 'hidden',
      weight: Number(values.weight),
      compare_mode: values.compare_mode,
      tolerance: numeric ? tolerance : null,
    }
    if (editing === 'new') await api(path, { method: 'POST', body })
    else await api(`/test-cases/${editing!.id}`, { method: 'PUT', body })
    toast('บันทึกชุดทดสอบแล้ว')
    onChanged()
  }

  const remove = (item: TestCase, position: number) => confirm({
    title: `ลบชุดทดสอบที่ ${position}?`,
    text: 'ข้อมูลเข้าและผลลัพธ์ของชุดนี้จะหายไปถาวร',
    action: 'ลบ',
    danger: true,
    run: async () => {
      await api(`/test-cases/${item.id}`, { method: 'DELETE' })
      toast('ลบชุดทดสอบแล้ว')
      onChanged()
    },
  })

  async function move(index: number, step: number) {
    const ids = cases.map((item) => item.id)
    ids.splice(index + step, 0, ...ids.splice(index, 1))
    setMoving(true)
    try {
      await api(`${path}/order`, { method: 'PUT', body: { ids } })
    } catch {
      toast('เรียงลำดับไม่สำเร็จ โหลดรายการล่าสุดให้แล้ว', 'error')
    } finally {
      setMoving(false)
      onChanged()
    }
  }

  return (
    <section className="block" data-aos="fade-up">
      <div className="section-head">
        <h2>ชุดทดสอบ{cases.length > 0 && ` (${cases.length} ชุด)`}</h2>
        {canEdit && <button type="button" className="btn btn-quiet btn-sm" onClick={() => setEditing('new')}>เพิ่มชุดทดสอบ</button>}
      </div>
      {cases.length === 0 && (
        <EmptyState title="ยังไม่มีชุดทดสอบ">เพิ่มชุดที่เปิดเผยให้นักศึกษาเห็นรูปแบบข้อมูล และชุดที่ซ่อนไว้สำหรับให้คะแนน</EmptyState>
      )}
      {cases.map((item, index) => (
        <m.article className="case" key={item.id} layout="position" layoutDependency={order} aria-label={`ชุดทดสอบ ${index + 1}`}>
          <div className="case-head">
            <h3>ชุดที่ {index + 1}</h3>
            {item.is_hidden ? <Badge icon="bi-eye-slash">ซ่อนจากนักศึกษา</Badge> : <Badge tone="wait" icon="bi-eye">เปิดเผย</Badge>}
            <span>น้ำหนัก {item.weight} จาก {total}</span>
            <span>{COMPARE[item.compare_mode]}{item.tolerance !== null && ` คลาดเคลื่อนได้ ${item.tolerance}`}</span>
            {canEdit && (
              <div className="buttons">
                <button type="button" className="btn btn-quiet btn-sm" onClick={() => setEditing(item)}>แก้ไข</button>
                <RowMenu label={`คำสั่งอื่นของชุดที่ ${index + 1}`}>
                  {index > 0 && <button type="button" disabled={moving} onClick={() => move(index, -1)}>เลื่อนขึ้น</button>}
                  {index < cases.length - 1 && <button type="button" disabled={moving} onClick={() => move(index, 1)}>เลื่อนลง</button>}
                  <button type="button" className="danger" onClick={() => remove(item, index + 1)}>ลบ</button>
                </RowMenu>
              </div>
            )}
          </div>
          <CaseData input={item.input_data ?? ''} output={item.expected_output ?? ''} />
        </m.article>
      ))}
      {editing && (
        <FormDialog wide title={editing === 'new' ? 'เพิ่มชุดทดสอบ' : 'แก้ไขชุดทดสอบ'} submitLabel="บันทึก" onSubmit={save} onClose={() => setEditing(null)}>
          <CaseFields item={editing === 'new' ? undefined : editing} />
        </FormDialog>
      )}
    </section>
  )
}

// สิ่งที่ผู้สอนมือใหม่มักวางผิดช่อง เตือนเท่านั้น เพราะโจทย์บางข้อใช้โค้ดเป็นข้อมูลจริง
const CODE = /\b(print|input|printf|scanf|len|range)\s*\(|^\s*(#include|import |from \w+ import|def |using |public |class )|System\.(in|out)|Console\.|\bstd::|\bc(in|out)\s*(<<|>>)/m
const LABELS = /ข้อมูลเข้า|ผลลัพธ์ที่ถูกต้อง/

function CaseFields({ item }: { item?: TestCase }) {
  const [mode, setMode] = useState<string>(item?.compare_mode ?? 'trim')
  const [input, setInput] = useState(item?.input_data ?? '')
  const [output, setOutput] = useState(item?.expected_output ?? '')
  const doubt = CODE.test(input)
    ? 'ข้อมูลเข้าดูเหมือนโค้ด ช่องนี้ใส่เฉพาะสิ่งที่พิมพ์ให้โปรแกรม เช่น 3 4 ถ้าจะลองโค้ดเฉลย ให้ใช้ "ทดลองรันด้วยเฉลย" ด้านล่างรายการชุดทดสอบ'
    : LABELS.test(output) || LABELS.test(input)
      ? 'มีชื่อช่องปนอยู่ในข้อมูล ผลลัพธ์ที่ถูกต้องใส่เฉพาะสิ่งที่โปรแกรมต้องพิมพ์ เช่น 7'
      : ''
  return (
    <>
      <p>ระบบพิมพ์ข้อมูลเข้าให้โปรแกรมของนักศึกษา แล้วเทียบสิ่งที่โปรแกรมพิมพ์ออกมากับผลลัพธ์ที่ถูกต้อง</p>
      <div className="field-row">
        <Area className="data" label="ข้อมูลเข้า" name="input_data" rows={6} placeholder="3 4" value={input} onChange={(event) => setInput(event.target.value)} spellCheck={false} />
        <Area className="data" label="ผลลัพธ์ที่ถูกต้อง" name="expected_output" rows={6} placeholder="7" value={output} onChange={(event) => setOutput(event.target.value)} spellCheck={false} />
      </div>
      <div role="status">{doubt && <div className="note warn mb-3"><p>{doubt} ถ้าตั้งใจใส่แบบนี้ บันทึกได้ตามปกติ</p></div>}</div>
      <div className="field-row">
        <Select label="ให้นักศึกษาเห็นหรือไม่" name="visibility" defaultValue={item?.is_hidden ? 'hidden' : 'sample'}>
          <option value="sample">เปิดเผย นักศึกษาเห็นเป็นตัวอย่าง</option>
          <option value="hidden">ซ่อน นักศึกษาไม่เห็นข้อมูล</option>
        </Select>
        <Field label="น้ำหนักคะแนน" name="weight" type="number" min={0} max={100} defaultValue={item?.weight ?? 1} required />
      </div>
      <div className="field-row">
        <Select label="วิธีเทียบผลลัพธ์" name="compare_mode" value={mode} onChange={(event) => setMode(event.target.value)}>
          {Object.entries(COMPARE).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
        {mode === 'numeric' && <Field label="คลาดเคลื่อนได้ไม่เกิน" name="tolerance" type="number" step="any" min={0} defaultValue={item?.tolerance ?? 0.001} required />}
      </div>
    </>
  )
}
