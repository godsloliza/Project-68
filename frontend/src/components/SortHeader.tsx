interface Props {
  label: string
  value: string
  sort: string
  onSort: (sort: string) => void
}

/** หัวคอลัมน์ที่กดเพื่อเรียง กดซ้ำเพื่อกลับไปลำดับเดิม */
export function SortHeader({ label, value, sort, onSort }: Props) {
  const active = sort === value
  return (
    <th scope="col" aria-sort={active ? 'ascending' : 'none'}>
      <button type="button" onClick={() => onSort(active ? '' : value)}>
        {label} <i className={`bi ${active ? 'bi-sort-down-alt' : 'bi-arrow-down-up'}`} aria-hidden="true" />
      </button>
    </th>
  )
}
