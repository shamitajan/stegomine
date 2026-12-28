import { FileUp } from 'lucide-react'
import type { Capacity } from '../api/client'
import { Button, Field, inputClass, Problem, Section, Segmented } from '../ui/controls'
import { bytes, CHANNEL_NAMES, count } from '../ui/format'
import type { Case } from '../workspace/useCase'
import { PasswordInput } from './PasswordInput'
import { payloadBytes, type HideDraft } from './useCapacity'

interface Props {
  state: Case
  draft: HideDraft
  capacity: Capacity | null
  onChange: (change: Partial<HideDraft>) => void
  onHidden: () => void
}

/** The first reason hiding cannot start, or null when everything is ready. */
function blocker({ state, draft, capacity }: Props): string | null {
  const minimum = state.limits?.min_password_chars ?? 8
  if (!state.images.original) return 'Open an original image first.'
  if (draft.kind === 'text' && !draft.text) return 'Enter a message to hide.'
  if (draft.kind === 'file' && !draft.file) return 'Choose a file to hide.'
  const size = payloadBytes(draft)
  if (state.limits && draft.kind === 'text' && size > state.limits.max_text_bytes)
    return 'This message is too long. Hide it as a file instead.'
  if (capacity && size > capacity.maximum_bytes)
    return `The payload is ${bytes(size - capacity.maximum_bytes)} too large for these settings.`
  if (draft.encrypt && draft.password.length < minimum)
    return `Enter a password of at least ${minimum} characters.`
  return null
}

export function HideForm(props: Props) {
  const { state, draft, onChange, onHidden } = props
  const reason = blocker(props)

  const toggleChannel = (name: string) => {
    const next = [...'RGB'].filter((c) => (c === name ? !draft.channels.includes(c) : draft.channels.includes(c)))
    if (next.length) onChange({ channels: next.join('') })
  }

  const submit = async () => {
    const payload =
      draft.kind === 'text'
        ? { kind: 'text' as const, text: draft.text }
        : { kind: 'file' as const, file: draft.file! }
    const { channels, bits, placement, encrypt, password } = draft
    if (await state.hide({ payload, channels, bits, placement, password: encrypt ? password : null })) onHidden()
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        if (!reason && !state.task) void submit()
      }}
    >
      <Section title="Payload">
        <Segmented
          label="Payload type"
          value={draft.kind}
          options={[
            { value: 'text', label: 'Message' },
            { value: 'file', label: 'File' },
          ]}
          onChange={(kind) => onChange({ kind })}
        />
        {draft.kind === 'text' ? (
          <textarea
            aria-label="Message to hide"
            rows={5}
            value={draft.text}
            onChange={(event) => onChange({ text: event.target.value })}
            placeholder="Message to hide"
            className={`${inputClass} block resize-y`}
          />
        ) : (
          <label className="flex cursor-pointer items-center gap-3 rounded border border-line-strong/60 bg-ground p-3 hover:bg-raised has-focus-visible:outline-2 has-focus-visible:outline-ore">
            <FileUp aria-hidden className="size-5 shrink-0 text-muted" />
            <span className="min-w-0">
              <span className="block truncate">{draft.file?.name ?? 'Choose any file'}</span>
              <span className="block text-xs text-muted">
                {draft.file
                  ? bytes(draft.file.size)
                  : state.limits && `Up to ${bytes(state.limits.max_payload_bytes)}`}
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
        )}
      </Section>

      <Section title="Steganography">
        <p className="text-xs text-muted">Conceals that a payload exists. It does not make it unreadable.</p>
        <Field label="Color channels">
          <div className="grid grid-cols-3 gap-1.5">
            {[...'RGB'].map((name) => (
              <label
                key={name}
                className={`flex cursor-pointer items-center gap-2 rounded border px-2 py-1.5 has-focus-visible:outline-2 has-focus-visible:outline-ore ${
                  draft.channels.includes(name) ? 'border-line-strong bg-raised' : 'border-line text-muted'
                }`}
              >
                <input
                  type="checkbox"
                  className="accent-ore"
                  checked={draft.channels.includes(name)}
                  onChange={() => toggleChannel(name)}
                />
                {CHANNEL_NAMES[name]}
              </label>
            ))}
          </div>
        </Field>
        <Field label="Bits per channel" hint="More bits hold more data and change the image more.">
          <Segmented
            label="Bits per channel"
            value={draft.bits}
            options={[1, 2, 3, 4].map((value) => ({ value, label: String(value) }))}
            onChange={(bits) => onChange({ bits })}
          />
        </Field>
        <Field
          label="Placement"
          hint={
            draft.placement === 'sequential'
              ? 'Fills the image from the top left.'
              : 'Spreads changes across the image. This is not a security feature.'
          }
        >
          <Segmented
            label="Placement"
            value={draft.placement}
            options={[
              { value: 'sequential', label: 'Sequential' },
              { value: 'scattered', label: 'Scattered' },
            ]}
            onChange={(placement) => onChange({ placement })}
          />
        </Field>
      </Section>

      <Section title="Encryption">
        <label className="flex cursor-pointer items-start gap-2.5">
          <input
            type="checkbox"
            className="mt-0.5 accent-ore"
            checked={draft.encrypt}
            onChange={(event) => onChange({ encrypt: event.target.checked, password: '' })}
          />
          <span>
            Encrypt with a password
            <span className="block text-xs text-muted">
              {draft.encrypt
                ? 'AES-256-GCM with an Argon2id key. A lost password cannot be recovered.'
                : 'Anyone with STEGOMINE will be able to read the payload.'}
            </span>
          </span>
        </label>
        {draft.encrypt && (
          <PasswordInput isNew value={draft.password} onChange={(password) => onChange({ password })} />
        )}
      </Section>

      <div className="sticky bottom-0 space-y-2 border-t border-line bg-panel px-4 py-3">
        {state.images.original?.detection.status === 'found' && (
          <p className="text-xs text-ore">
            This image already holds a STEGOMINE payload. Hiding another one may destroy it in the new image.
          </p>
        )}
        {state.problem?.task === 'hide' && <Problem>{state.problem.message}</Problem>}
        <Button
          type="submit"
          tone="primary"
          className="w-full"
          busy={state.task === 'hide'}
          disabled={reason !== null || state.task !== null}
        >
          {state.task === 'hide' ? 'Hiding' : draft.encrypt ? 'Encrypt and hide' : 'Hide payload'}
        </Button>
        <p className="text-xs text-muted" aria-live="polite">
          {reason ?? `Creates a new image. ${count(payloadBytes(draft))} bytes will be hidden.`}
        </p>
      </div>
    </form>
  )
}
