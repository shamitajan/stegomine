import { useState } from 'react'
import { Button, Problem, Section, Segmented } from '../ui/controls'
import type { Case } from '../workspace/useCase'
import { PasswordInput } from './PasswordInput'
import { RawData } from './RawData'

/** Mounted fresh for each image, so a password never carries over to another one. */
export function ExtractForm({ state, onRecovered }: { state: Case; onRecovered: () => void }) {
  const [password, setPassword] = useState('')
  const [index, setIndex] = useState(0)
  const detection = state.images.suspect?.detection
  const payload = detection?.payloads[index]

  return (
    <>
      <form
        className="border-b border-line"
        onSubmit={async (event) => {
          event.preventDefault()
          if (payload && !state.task && (await state.extract(payload.encrypted ? password : null, index))) onRecovered()
        }}
      >
        <Section title="Recovery">
          {!detection && <p className="text-muted">Open a stego or suspected image above to look for a payload.</p>}
          {detection?.status === 'none' && (
            <p className="text-muted">
              No STEGOMINE payload was found. The image may still hold data hidden by another tool, which you can look
              for below.
            </p>
          )}
          {detection?.status === 'damaged' && (
            <Problem>A STEGOMINE payload is present but damaged. The image was changed after hiding.</Problem>
          )}
          {detection?.status === 'unsupported' && (
            <Problem>This payload was made by a different version of STEGOMINE and cannot be read here.</Problem>
          )}
          {payload && (
            <>
              {detection.payloads.length > 1 && (
                <Segmented
                  label="Payload to recover"
                  value={index}
                  options={detection.payloads.map((item) => ({
                    value: item.index,
                    label: `Payload ${item.index + 1}`,
                  }))}
                  onChange={setIndex}
                />
              )}
              <p>
                {payload.encrypted ? 'An encrypted' : 'An unencrypted'}{' '}
                {payload.payload_type === 'text' ? 'message' : 'file'} was found.
              </p>
              {payload.encrypted && <PasswordInput isNew={false} value={password} onChange={setPassword} />}
              {state.problem?.task === 'extract' && <Problem>{state.problem.message}</Problem>}
              <Button
                type="submit"
                tone="primary"
                className="w-full"
                busy={state.task === 'extract'}
                disabled={state.task !== null || (payload.encrypted && !password)}
              >
                {state.task === 'extract' ? 'Recovering' : payload.encrypted ? 'Decrypt and recover' : 'Recover payload'}
              </Button>
            </>
          )}
        </Section>
      </form>
      {detection && <RawData state={state} />}
    </>
  )
}
