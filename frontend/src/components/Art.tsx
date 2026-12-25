import type { ReactElement } from 'react'

export type ArtName = 'sheet' | 'search' | 'done' | 'people' | 'chart' | 'bell' | 'compare' | 'lost' | 'locked'

/** แผ่นโค้ดที่มีเลขบรรทัด เป็นฉากหลักของทุกภาพ บรรทัดหนึ่งคือ [ย่อหน้า, ความกว้าง] */
function Sheet({ x = 0, lines, faint }: { x?: number; lines: [number, number][]; faint?: boolean }) {
  return (
    <g transform={`translate(${x} 0)`} opacity={faint ? 0.55 : 1}>
      <rect className="art-page" x="22" y="14" width="84" height="92" rx="6" />
      <path className="art-line" d="M38 14v92" />
      {lines.map(([indent, width], row) => (
        <g key={row}>
          <path className="art-line" d={`M28 ${30 + row * 12}h5`} />
          <path className="art-code" d={`M${46 + indent} ${30 + row * 12}h${width}`} />
        </g>
      ))}
    </g>
  )
}

const CODE: [number, number][] = [[0, 34], [8, 26], [8, 40], [16, 22], [8, 18], [0, 30]]

const ART: Record<ArtName, ReactElement> = {
  sheet: <><Sheet x={14} lines={[]} faint /><Sheet lines={[[0, 30], [8, 20]]} /><path className="art-lamp" d="M54 49v11" /></>,
  search: <><Sheet lines={CODE} /><circle className="art-glass" cx="96" cy="70" r="19" /><path className="art-handle" d="m110 84 16 16" /></>,
  done: <><Sheet lines={CODE} /><circle className="art-seal" cx="104" cy="84" r="18" /><path className="art-tick" d="m96 84 6 6 11-12" /></>,
  people: <><Sheet lines={[[0, 34], [8, 26]]} />{[62, 100].map((x) => <g key={x}><circle className="art-seal" cx={x} cy="70" r="11" /><path className="art-body" d={`M${x - 19} 106a19 19 0 0 1 38 0z`} /></g>)}</>,
  chart: <><Sheet lines={[]} /><path className="art-bar" d="M54 96V72M70 96V56" /><path className="art-lamp wide" d="M86 96V38" /></>,
  bell: <><Sheet lines={CODE.slice(0, 3)} /><path className="art-body" d="M84 92c6-5 5-14 6-22a14 14 0 0 1 28 0c1 8 0 17 6 22z" /><circle className="art-dot" cx="104" cy="98" r="5" /></>,
  compare: <><Sheet x={-14} lines={CODE} /><g transform="translate(46 10)"><Sheet x={-6} lines={[[0, 20], [8, 34], [0, 40], [8, 16], [16, 26], [0, 12]]} /></g></>,
  lost: <><Sheet lines={CODE.slice(0, 4)} /><path className="art-tear" d="M20 82l12-8 12 9 12-9 12 9 12-9 12 9 16-10v36H20z" /><path className="art-lamp" d="M92 26a10 10 0 1 1 12 12q-3 2-3 7M101 56v.5" /></>,
  locked: <><Sheet lines={CODE} /><path className="art-shackle" d="M92 72v-9a12 12 0 0 1 24 0v9" /><rect className="art-body" x="84" y="72" width="40" height="30" rx="5" /><path className="art-lamp" d="M104 83v8" /></>,
}

/** ภาพประกอบที่วาดเองทั้งหมด เป็นของตกแต่ง ข้อความข้าง ๆ บอกเรื่องครบแล้ว */
export const Art = ({ name }: { name: ArtName }) => (
  <svg className="art" viewBox="0 0 150 120" aria-hidden="true" fill="none">{ART[name]}</svg>
)
