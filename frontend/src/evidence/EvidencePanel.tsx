import { Check, Copy, Download, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { api, type Capacity, type Quality, type Recovered } from '../api/client'
import { Button, Facts, Section } from '../ui/controls'
import { bytes, count, describeSettings, percent } from '../ui/format'
import { saveBlob } from '../ui/save'
import { suspectName, type Case, type Operation } from '../workspace/useCase'
import { AnalysisSections } from './AnalysisSections'
import { ComparisonFacts } from './ComparisonFacts'

interface Props {
  state: Case
  operation: Operation
  capacity: Capacity | null
  payloadSize: number
  comparison: Quality | null
}

export function EvidencePanel({ state, operation, capacity, payloadSize, comparison }: Props) {
  const evidence = state.images[state.active] ?? state.images.original ?? state.images.suspect
  if (!evidence) {
    return (
      <div className="space-y-3 p-4 text-muted">
        <h2 className="text-[13px] font-semibold text-ink">Evidence</h2>
        <p>What STEGOMINE learns about your images appears here:</p>
        <ul className="list-disc space-y-1 pl-4">
          <li>Image details and how much data fits</li>
          <li>Hidden and recovered payloads</li>
          <li>Analysis findings and comparisons</li>
        </ul>
      </div>
    )
  }
  const { image, detection } = evidence
  const made = image.embed
  const isSuspect = evidence === state.images.suspect

  return (
    <>
      {isSuspect && state.recovered && <RecoveredPayload recovered={state.recovered} />}

      {operation === 'hide' && state.images.original && (
        <Section title="Embedding capacity">
          <CapacityMeter capacity={capacity} used={payloadSize} />
        </Section>
      )}

      {operation === 'analyze' && comparison && (
        <Section title={`Original and ${suspectName(state.images).toLowerCase()}`}>
          <ComparisonFacts comparison={comparison} />
        </Section>
      )}
      {operation === 'analyze' && evidence.analysis && <AnalysisSections analysis={evidence.analysis} />}

      {made && operation !== 'analyze' && (
        <Section title="Hidden payload">
          <Facts
            rows={[
              ['Content', `${made.payload_type === 'text' ? 'Message' : 'File'}, ${bytes(made.payload_bytes)}`],
              ['Encryption', made.encrypted ? 'AES-256-GCM' : 'None'],
              ['Method', describeSettings(made.settings)],
              ['Pixels changed', `${count(made.quality.changed_pixels)} (${percent(made.quality.changed_pixels, made.quality.total_pixels)})`],
              ['MSE', made.quality.mse.toPrecision(3)],
              ['PSNR', made.quality.psnr === null ? 'Infinite, no change' : `${made.quality.psnr.toFixed(2)} dB`],
            ]}
          />
          <a
            href={api.fileUrl(image.id, true)}
            download={image.filename}
            className="flex min-h-8 items-center justify-center gap-2 rounded bg-ore px-3 py-1.5 font-semibold text-ore-ink hover:bg-[#f2b356]"
          >
            <Download aria-hidden className="size-4" />
            Download stego image
          </a>
          <p className="text-xs text-muted">
            Share the PNG file itself. Converting, resizing or sending it through apps that compress images destroys
            the payload.
          </p>
        </Section>
      )}

      {!made && operation !== 'analyze' && (
        <Section title="Payload">
          {detection.status === 'found' ? (
            detection.payloads.map((payload) => (
              <Facts
                key={payload.index}
                rows={[
                  ['Found', `STEGOMINE ${payload.payload_type === 'text' ? 'message' : 'file'}, version ${payload.version}`],
                  ['Encryption', payload.encrypted ? 'AES-256-GCM' : 'None'],
                  ['Method', describeSettings(payload.settings)],
                  ['Stored size', bytes(payload.stored_bytes)],
                ]}
              />
            ))
          ) : (
            <p className="text-muted">
              {
                {
                  damaged: 'A STEGOMINE payload is present but damaged.',
                  unsupported: 'A STEGOMINE payload from a different version is present.',
                  none: 'No STEGOMINE payload found.',
                }[detection.status]
              }
            </p>
          )}
        </Section>
      )}

      <Section title="Image">
        <Facts
          rows={[
            ['File', image.filename],
            ['Dimensions', `${count(image.width)} × ${count(image.height)}`],
            ['File size', bytes(image.file_bytes)],
            ['Color', `${image.color_mode}, ${image.bit_depth}-bit`],
            ['Transparency', image.has_alpha ? 'Yes, kept unchanged' : 'No'],
            ...(image.trailing_bytes
              ? [['After image end', bytes(image.trailing_bytes)] as [string, string]]
              : []),
          ]}
        />
        {image.converted_to_rgb && (
          <p className="text-xs text-muted">
            This image is {image.color_mode}. It is processed as RGB, and new images are saved as RGB.
          </p>
        )}
        <Hash label="File SHA-256" value={image.sha256} />
      </Section>
    </>
  )
}

function CapacityMeter({ capacity, used }: { capacity: Capacity | null; used: number }) {
  if (!capacity) return <p className="text-muted">Calculating</p>
  const { maximum_bytes: maximum } = capacity
  const over = used > maximum
  const share = maximum ? Math.min(100, (used / maximum) * 100) : used ? 100 : 0
  return (
    <>
      <div
        role="meter"
        aria-label="Capacity used"
        aria-valuemin={0}
        aria-valuemax={maximum}
        aria-valuenow={Math.min(used, maximum)}
        className="h-2 overflow-hidden rounded-full bg-ground"
      >
        <div className={`h-full ${over ? 'bg-bad' : 'bg-ore'}`} style={{ width: `${share}%` }} />
      </div>
      <Facts
        rows={[
          ['Payload', `${count(used)} bytes`],
          ['Available', `${count(maximum)} bytes`],
          ['Used', over ? 'Too large' : percent(used, maximum)],
          ['Container overhead', `${count(capacity.overhead_bytes)} bytes`],
        ]}
      />
    </>
  )
}

function RecoveredPayload({ recovered }: { recovered: Recovered }) {
  const save = () => {
    const raw = Uint8Array.from(atob(recovered.content_base64), (char) => char.charCodeAt(0))
    // A generic type keeps the browser from opening the file.
    saveBlob(new Blob([raw], { type: 'application/octet-stream' }), recovered.filename ?? 'message.txt')
  }
  return (
    <Section title="Recovered payload">
      <p className="flex items-center gap-2 text-good" role="status">
        <ShieldCheck aria-hidden className="size-4" />
        {recovered.authenticated ? 'Decrypted and authenticated' : 'Integrity verified'}
      </p>
      {recovered.text !== null && (
        <pre
          data-testid="recovered-text"
          className="max-h-60 overflow-auto rounded border border-line bg-ground p-3 font-mono text-xs break-words whitespace-pre-wrap"
        >
          {recovered.text}
        </pre>
      )}
      <Facts
        rows={[
          ...(recovered.filename ? [['File', recovered.filename] as [string, string]] : []),
          ['Size', bytes(recovered.size_bytes)],
        ]}
      />
      <Hash label="Payload SHA-256" value={recovered.sha256} />
      <Button className="w-full" onClick={save}>
        <Download aria-hidden className="size-4" />
        {recovered.text === null ? 'Save recovered file' : 'Save as text file'}
      </Button>
      {recovered.text === null && (
        <p className="text-xs text-muted">Treat recovered files as untrusted. STEGOMINE never opens them.</p>
      )}
    </Section>
  )
}

function Hash({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(value)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  const Icon = copied ? Check : Copy
  return (
    <div>
      <div className="flex items-center justify-between text-muted">
        {label}
        <button
          type="button"
          aria-label={copied ? 'Copied' : `Copy ${label}`}
          onClick={() => void copy()}
          className="rounded p-1 hover:bg-raised hover:text-ink"
        >
          <Icon aria-hidden className="size-3.5" />
        </button>
      </div>
      <code className="block font-mono text-[11px] break-all">{value}</code>
    </div>
  )
}
