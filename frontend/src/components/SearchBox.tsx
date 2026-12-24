import { useEffect, useState } from 'react'

/** ค้นหาหลังหยุดพิมพ์ 300 ms โดย onSearch ควรเป็น setState */
export function SearchBox({ label, onSearch, initial = '' }: { label: string; onSearch: (text: string) => void; initial?: string }) {
  const [text, setText] = useState(initial)
  useEffect(() => {
    const timer = setTimeout(() => onSearch(text.trim()), 300)
    return () => clearTimeout(timer)
  }, [text, onSearch])
  return (
    <input
      type="search"
      className="form-control search"
      aria-label={label}
      placeholder={label}
      maxLength={100}
      value={text}
      onChange={(event) => setText(event.target.value)}
    />
  )
}
