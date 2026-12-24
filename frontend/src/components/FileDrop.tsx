import { useState } from 'react'

interface Props {
  label: string
  help: string
  accept: string
  multiple?: boolean
  disabled?: boolean
  onFiles: (files: File[]) => void
}

/** ช่องเลือกไฟล์ทับอยู่ทั้งกรอบ จึงคลิก ลากไฟล์มาวาง และใช้คีย์บอร์ดได้โดยไม่ต้องเขียนเพิ่ม */
export function FileDrop({ label, help, accept, multiple, disabled, onFiles }: Props) {
  const [over, setOver] = useState(false)
  return (
    <div
      className={over ? 'drop over' : 'drop'}
      onDragEnter={() => setOver(true)}
      onDragLeave={() => setOver(false)}
      onDrop={() => setOver(false)}
    >
      <span><strong>เลือกไฟล์</strong> หรือลากมาวางที่นี่</span>
      <p>{help}</p>
      <input
        type="file"
        aria-label={label}
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        onChange={(event) => {
          onFiles([...(event.target.files ?? [])])
          event.target.value = '' // เลือกไฟล์ชื่อเดิมซ้ำได้หลังแก้ไข
        }}
      />
    </div>
  )
}
