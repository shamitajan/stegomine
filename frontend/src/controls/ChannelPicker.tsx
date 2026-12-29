import { CHANNEL_NAMES } from '../ui/format'

/** Chooses one or more color channels. The last one cannot be removed. */
export function ChannelPicker({ value, onChange }: { value: string; onChange: (channels: string) => void }) {
  const toggleChannel = (name: string) => {
    const next = [...'RGB'].filter((c) => (c === name ? !value.includes(c) : value.includes(c)))
    if (next.length) onChange(next.join(''))
  }
  return (
    <div className="grid grid-cols-3 gap-1.5">
      {[...'RGB'].map((name) => (
        <label
          key={name}
          className={`flex cursor-pointer items-center gap-2 rounded border px-2 py-1.5 has-focus-visible:outline-2 has-focus-visible:outline-ore ${
            value.includes(name) ? 'border-line-strong bg-raised' : 'border-line text-muted'
          }`}
        >
          <input
            type="checkbox"
            className="accent-ore"
            checked={value.includes(name)}
            onChange={() => toggleChannel(name)}
          />
          {CHANNEL_NAMES[name]}
        </label>
      ))}
    </div>
  )
}
