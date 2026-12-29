import { FileUp } from 'lucide-react'
import type { Limits } from '../api/client'
import { inputClass } from '../ui/controls'
import { bytes } from '../ui/format'

interface Props {
  kind: 'text' | 'file'
  text: string
  file: File | null
  limits: Limits | null
  onChange: (change: { text?: string; file?: File }) => void
}

/** The message box or the file picker, depending on the kind of payload. */
export function PayloadContent({ kind, text, file, limits, onChange }: Props) {
  return kind === 'text' ? (
    <textarea
      aria-label="Message to hide"
      rows={5}
      value={text}
      onChange={(event) => onChange({ text: event.target.value })}
      placeholder="Message to hide"
      className={`${inputClass} block resize-y`}
    />
  ) : (
    <label className="flex cursor-pointer items-center gap-3 rounded border border-line-strong/60 bg-ground p-3 hover:bg-raised has-focus-visible:outline-2 has-focus-visible:outline-ore">
      <FileUp aria-hidden className="size-5 shrink-0 text-muted" />
      <span className="min-w-0">
        <span className="block truncate">{file?.name ?? 'Choose any file'}</span>
        <span className="block text-xs text-muted">
          {file
            ? bytes(file.size)
            : limits && `Up to ${bytes(limits.max_payload_bytes)}`}
        </span>
      </span>
      <input
        type="file"
        aria-label="File to hide"
        className="sr-only"
        onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) onChange({ file })
        }}
      />
    </label>
  )
}
