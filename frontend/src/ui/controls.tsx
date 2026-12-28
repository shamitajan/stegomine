import { CircleAlert, LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

export function Button({
  tone = 'plain',
  busy = false,
  className = '',
  children,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { tone?: 'primary' | 'plain'; busy?: boolean }) {
  const tones = {
    primary: 'bg-ore text-ore-ink font-semibold hover:bg-[#f2b356]',
    plain: 'border border-line-strong/60 bg-raised hover:border-line-strong',
  }
  return (
    <button
      type="button"
      {...rest}
      disabled={rest.disabled || busy}
      className={`inline-flex min-h-8 items-center justify-center gap-2 rounded px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-45 ${tones[tone]} ${className}`}
    >
      {busy && <LoaderCircle aria-hidden className="size-4 animate-spin" />}
      {children}
    </button>
  )
}

export function Segmented<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  /** `name` is read aloud in place of a label that is too short to stand alone. */
  options: { value: T; label: string; name?: string; disabled?: string }[]
  onChange: (value: T) => void
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex rounded border border-line bg-ground p-0.5">
      {options.map((option) => (
        <label
          key={option.value}
          title={option.disabled ?? option.name}
          className={`relative flex-1 rounded-[3px] px-2 py-1 text-center whitespace-nowrap has-focus-visible:outline-2 has-focus-visible:outline-ore ${
            option.value === value ? 'bg-raised font-medium text-ink' : 'text-muted'
          } ${option.disabled ? 'opacity-45' : 'cursor-pointer hover:text-ink'}`}
        >
          <input
            type="radio"
            className="absolute inset-0 cursor-[inherit] opacity-0"
            name={label}
            aria-label={option.name}
            checked={option.value === value}
            disabled={Boolean(option.disabled)}
            onChange={() => onChange(option.value)}
          />
          {option.label}
        </label>
      ))}
    </div>
  )
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <div className="text-muted">{label}</div>
      {children}
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  )
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="space-y-3 border-b border-line px-4 py-4 last:border-b-0">
      <h2 className="text-[13px] font-semibold">{title}</h2>
      {children}
    </section>
  )
}

export function Problem({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="flex gap-2 rounded border border-bad/50 bg-bad/10 px-3 py-2 text-bad">
      <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
      <span>{children}</span>
    </p>
  )
}

export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5">
      {rows.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="text-muted">{name}</dt>
          <dd className="text-right break-words tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

export const inputClass =
  'w-full rounded border border-line-strong/60 bg-ground px-2.5 py-1.5 placeholder:text-muted/80 hover:border-line-strong'
