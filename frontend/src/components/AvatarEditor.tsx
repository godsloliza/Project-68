import { useCallback, useEffect, useRef, useState, type PointerEvent } from 'react'
import { api, ApiError, type User } from '../api'
import { FileDrop } from './FileDrop'
import { FormDialog } from './FormDialog'

const SIDE = 512
const TYPES = ['image/jpeg', 'image/png', 'image/webp']
const STEP = 16

interface Props {
  /** ปรับรูปที่ใช้อยู่ ถ้าไม่ใส่จะเริ่มจากเลือกไฟล์ */
  current?: string
  onSaved: (user: User) => void
  onClose: () => void
}

/** เลือกและจัดรูปในเบราว์เซอร์ ส่งขึ้นไปเฉพาะส่วนที่ตัดแล้ว เซิร์ฟเวอร์ตรวจและวาดใหม่อีกครั้ง */
export function AvatarEditor({ current, onSaved, onClose }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [image, setImage] = useState<ImageBitmap>()
  const [problem, setProblem] = useState<string>()
  const [zoom, setZoom] = useState(1)
  const [turn, setTurn] = useState(0)
  const [at, setAt] = useState({ x: 0, y: 0 })
  const drag = useRef<{ x: number; y: number } | null>(null)

  const open = useCallback(async (file: Blob) => {
    setProblem(undefined)
    try {
      if (!TYPES.includes(file.type)) throw new Error('type')
      const found = await createImageBitmap(file, { imageOrientation: 'from-image' })
      setImage(found)
      setZoom(1)
      setTurn(0)
      setAt({ x: 0, y: 0 })
    } catch {
      setProblem('เปิดรูปนี้ไม่ได้ ใช้รูป JPEG, PNG หรือ WebP')
    }
  }, [])

  useEffect(() => {
    if (current) fetch(current).then((response) => response.blob()).then(open).catch(() => setProblem('โหลดรูปเดิมไม่ได้ เลือกรูปใหม่ได้เลย'))
  }, [current, open])

  // รูปเต็มกรอบเสมอ จึงเลื่อนได้ไม่เกินขอบรูป
  const sideways = turn % 2 === 1
  const scale = image ? (SIDE / Math.min(image.width, image.height)) * zoom : 1
  const width = image ? (sideways ? image.height : image.width) * scale : SIDE
  const height = image ? (sideways ? image.width : image.height) * scale : SIDE
  const limit = (value: number, size: number) => Math.min(Math.max(value, (SIDE - size) / 2), (size - SIDE) / 2)
  const x = limit(at.x, width)
  const y = limit(at.y, height)
  const move = (dx: number, dy: number) => setAt({ x: limit(x + dx, width), y: limit(y + dy, height) })

  useEffect(() => {
    const paint = canvas.current?.getContext('2d')
    if (!paint || !image) return
    paint.setTransform(1, 0, 0, 1, 0, 0)
    paint.fillStyle = '#fff'
    paint.fillRect(0, 0, SIDE, SIDE)
    paint.translate(SIDE / 2 + x, SIDE / 2 + y)
    paint.rotate((turn * Math.PI) / 2)
    paint.scale(scale, scale)
    paint.imageSmoothingQuality = 'high'
    paint.drawImage(image, -image.width / 2, -image.height / 2)
  }, [image, x, y, scale, turn])

  function dragged(event: PointerEvent<HTMLCanvasElement>) {
    if (!drag.current) return
    const ratio = SIDE / event.currentTarget.clientWidth
    move((event.clientX - drag.current.x) * ratio, (event.clientY - drag.current.y) * ratio)
    drag.current = { x: event.clientX, y: event.clientY }
  }

  async function save() {
    if (!image) throw new ApiError(0, 'เลือกรูปก่อนบันทึก')
    const made = await new Promise<Blob | null>((done) => canvas.current!.toBlob(done, 'image/webp', 0.92))
    if (!made) throw new ApiError(0, 'เตรียมรูปไม่สำเร็จ ลองเลือกรูปอื่น')
    onSaved(await api<User>('/auth/me/avatar', { method: 'PUT', body: made }))
  }

  return (
    <FormDialog title="รูปโปรไฟล์" submitLabel="บันทึกรูป" onSubmit={save} onClose={onClose}>
      {problem && <div className="alert alert-danger" role="alert">{problem}</div>}
      {image && (
        <div className="cropper">
          <canvas
            ref={canvas}
            width={SIDE}
            height={SIDE}
            tabIndex={0}
            role="img"
            aria-label="ตัวอย่างรูป ลากหรือกดปุ่มลูกศรเพื่อเลื่อน"
            onPointerDown={(event) => { event.currentTarget.setPointerCapture(event.pointerId); drag.current = { x: event.clientX, y: event.clientY } }}
            onPointerMove={dragged}
            onPointerUp={() => { drag.current = null }}
            onPointerCancel={() => { drag.current = null }}
            onKeyDown={(event) => {
              const step = { ArrowLeft: [-STEP, 0], ArrowRight: [STEP, 0], ArrowUp: [0, -STEP], ArrowDown: [0, STEP] }[event.key]
              if (!step) return
              event.preventDefault()
              move(step[0], step[1])
            }}
          />
          <div>
            <label className="form-label" htmlFor="zoom">ขนาด</label>
            <input id="zoom" type="range" className="form-range" min={1} max={4} step={0.05} value={zoom} onChange={(event) => setZoom(Number(event.target.value))} />
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => { setTurn((turn + 1) % 4); setAt({ x: 0, y: 0 }) }}><i className="bi bi-arrow-clockwise" aria-hidden="true" /> หมุน 90 องศา</button>
            <p className="form-text mb-0">ลากรูปเพื่อเลื่อน ส่วนในวงกลมคือส่วนที่คนอื่นเห็น</p>
          </div>
        </div>
      )}
      <FileDrop label="เลือกรูปโปรไฟล์" accept={TYPES.join(',')} help="รูป JPEG, PNG หรือ WebP" onFiles={([file]) => file && void open(file)} />
    </FormDialog>
  )
}
