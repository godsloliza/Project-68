import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from 'react'

type InputProps = InputHTMLAttributes<HTMLInputElement> & { label: string; help?: string }

export function Field({ label, help, ...input }: InputProps) {
  const id = useId()
  return (
    <div className="field">
      <label className="form-label" htmlFor={id}>{label}</label>
      <input id={id} className="form-control" aria-describedby={help && `${id}-help`} {...input} />
      {help && <p id={`${id}-help`} className="form-text">{help}</p>}
    </div>
  )
}

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }

export function Select({ label, children, ...select }: SelectProps) {
  const id = useId()
  return (
    <div className="field">
      <label className="form-label" htmlFor={id}>{label}</label>
      <select id={id} className="form-select" {...select}>{children}</select>
    </div>
  )
}
