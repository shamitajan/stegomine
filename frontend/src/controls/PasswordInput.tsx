import { Eye, EyeOff } from 'lucide-react'
import { useState } from 'react'
import { inputClass } from '../ui/controls'

export function PasswordInput({
  value,
  onChange,
  isNew,
}: {
  value: string
  onChange: (value: string) => void
  isNew: boolean
}) {
  const [visible, setVisible] = useState(false)
  const Icon = visible ? EyeOff : Eye
  return (
    <div className="relative">
      <input
        type={visible ? 'text' : 'password'}
        aria-label="Password"
        autoComplete={isNew ? 'new-password' : 'off'}
        spellCheck={false}
        maxLength={1024}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={`${inputClass} pr-9`}
      />
      <button
        type="button"
        aria-label={visible ? 'Hide password' : 'Show password'}
        onClick={() => setVisible(!visible)}
        className="absolute inset-y-0 right-0 px-2.5 text-muted hover:text-ink"
      >
        <Icon aria-hidden className="size-4" />
      </button>
    </div>
  )
}
