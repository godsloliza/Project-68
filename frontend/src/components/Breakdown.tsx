import { COMPONENTS, componentReason, deductionReason, elementName, type Breakdown as Data, type RubricSummary, COMPONENT_KEYS } from '../rubric'
import { points } from '../judging'
import { Meter } from './Charts'

/** ที่มาของคะแนนอัตโนมัติ: ได้จากอะไร หักเพราะอะไร */
export function Breakdown({ data }: { data: Data }) {
  return (
    <section className="block breakdown" aria-labelledby="breakdown-title" data-aos="fade-up">
      <div className="section-head">
        <h2 id="breakdown-title">ที่มาของคะแนน</h2>
        <p className="mb-0">ทำได้ {points(data.progress)}% ของเกณฑ์ทั้งหมด</p>
      </div>
      <ul className="parts">
        {data.components.map((item) => (
          <li key={item.key}>
            <i className={`bi ${COMPONENTS[item.key].icon}`} aria-hidden="true" />
            <div>
              <Meter value={item.percent ?? 0} label={COMPONENTS[item.key].name} text={item.percent === null ? 'ไม่คิดคะแนน' : `${points(item.earned)} จาก ${points(item.max)}`} />
              <small>{componentReason(item.key, data)}</small>
            </div>
          </li>
        ))}
      </ul>
      {data.elements.length > 0 && (
        <>
          <h3>ส่วนที่โจทย์กำหนด</h3>
          <ul className="checks">
            {data.elements.map((item, index) => (
              <li key={index}>
                <i className={`bi ${item.found === null ? 'bi-dash-circle' : item.found ? 'bi-check-circle-fill good' : 'bi-x-circle-fill bad'}`} aria-hidden="true" />
                <span>{elementName(item)}{item.hidden && item.kind && <small> (นักศึกษาไม่เห็นข้อนี้)</small>}</span>
                <b>{item.found === null ? 'ตรวจไม่ได้' : item.kind === 'no_call' ? (item.found ? 'ไม่ได้ใช้' : 'พบว่าใช้') : item.found ? 'มี' : 'ไม่พบ'}</b>
              </li>
            ))}
          </ul>
        </>
      )}
      {!data.compiled && data.elements.some((item) => item.found === false && item.deduct > 0) && <p className="form-text">โค้ดที่คอมไพล์ไม่ผ่านอาจอ่านได้ไม่ครบ จึงไม่ถูกหักเพิ่มเพราะส่วนที่หาไม่พบ</p>}
      {data.unused.length > 0 && <p className="form-text">เขียนไว้แต่ไม่ถูกเรียกใช้ จึงไม่นับ: {data.unused.join(', ')}</p>}
      <table className="sum">
        <caption className="visually-hidden">การคิดคะแนนรวม</caption>
        <tbody>
          <tr><th scope="row">รวมทุกด้าน</th><td>{points(data.before)}</td></tr>
          {data.deductions.map((item, index) => <tr key={index} className="minus"><th scope="row">{deductionReason(item, data)}</th><td>-{points(item.points)}</td></tr>)}
          {data.deductions.length === 0 && <tr><th scope="row">ไม่มีรายการที่ถูกหัก</th><td>0</td></tr>}
          <tr className="total"><th scope="row">คะแนนอัตโนมัติ</th><td>{points(data.total)} จาก {data.max_score} <small>({points(Math.round(data.total * 10000 / data.max_score) / 100)}%)</small></td></tr>
        </tbody>
      </table>
    </section>
  )
}

/** เกณฑ์ในหน้างาน นักศึกษารู้ก่อนส่งว่าคะแนนมาจากอะไร */
export function RubricCard({ rubric }: { rubric: RubricSummary }) {
  return (
    <section className="panel" data-aos="fade-up">
      <h2>เกณฑ์คะแนน</h2>
      <dl className="facts wide-label">
        {COMPONENT_KEYS.filter((key) => rubric.weights[key] > 0).map((key) => (
          <div key={key} className="d-contents"><dt>{COMPONENTS[key].name}</dt><dd>{rubric.weights[key]}%</dd></div>
        ))}
      </dl>
      {rubric.elements.length > 0 && (
        <>
          <h3 className="mt-4">ส่วนที่ต้องมี</h3>
          <ul className="plain">
            {rubric.elements.map((item) => <li key={`${item.kind} ${item.name}`}>{elementName(item)}{item.deduct > 0 && <small> ไม่ทำตามหัก {item.deduct}%</small>}</li>)}
          </ul>
        </>
      )}
      {rubric.hidden_elements > 0 && <p className="form-text">มีข้อกำหนดที่ไม่เปิดเผยอีก {rubric.hidden_elements} ข้อ</p>}
      <p className="form-text mb-0">โค้ดที่คอมไพล์ไม่ผ่านยังได้คะแนนโครงสร้าง แต่รวมไม่เกิน {rubric.failed_cap}% ถ้าผ่านทุกชุดได้คะแนนโครงสร้างเต็มไม่ว่าใช้วิธีใด</p>
    </section>
  )
}
