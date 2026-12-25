import { useEffect, useState } from 'react'

/** ค้นหาหลังหยุดพิมพ์ 300 ms ส่ง value เป็นคำที่ใช้กรองอยู่ ช่องจะล้างตามเมื่อถูกล้างจากที่อื่น */
export function SearchBox({ label, onSearch, value }: { label: string; onSearch: (text: string) => void; value: string }) {
  const [text, setText] = useState(value)
  const [sent, setSent] = useState(value)
  const [seen, setSeen] = useState(value)
  if (value !== seen) {
    setSeen(value)
    if (value !== sent) {
      setSent(value)
      setText(value)
    }
  }
  useEffect(() => {
    const word = text.trim()
    if (word === sent) return
    const timer = setTimeout(() => {
      setSent(word)
      onSearch(word)
    }, 300)
    return () => clearTimeout(timer)
  }, [text, sent, onSearch])
  return (
    <span className="search">
      <i className="bi bi-search" aria-hidden="true" />
      <input
        type="search"
        className="form-control"
        aria-label={label}
        placeholder={label}
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
    </span>
  )
}
