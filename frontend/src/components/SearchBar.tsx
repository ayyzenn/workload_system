import type { ChangeEvent } from 'react'
import { TextField } from '@/components/TextField'
import './SearchBar.css'

type SearchBarProps = {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  name?: string
  label?: string
  disabled?: boolean
  /** Sit inside a parent toolbar without its own surface card. */
  embedded?: boolean
  className?: string
}

export function SearchBar({
  value,
  onChange,
  placeholder = 'Search…',
  name = 'search',
  label = 'Search',
  disabled = false,
  embedded = false,
  className,
}: SearchBarProps) {
  const rootClass = [
    'search-bar',
    embedded ? 'search-bar--embedded' : 'surface surface--compact',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div className={rootClass}>
      <TextField
        name={name}
        label={label}
        placeholder={placeholder}
        value={value}
        disabled={disabled}
        onChange={(event: ChangeEvent<HTMLInputElement>) => onChange(event.target.value)}
      />
    </div>
  )
}
