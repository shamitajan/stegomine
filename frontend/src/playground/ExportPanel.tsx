import { FileJson, FileText } from 'lucide-react'
import { useState } from 'react'
import type { ReportFormat } from '../api/client'
import { Button } from '../ui/controls'
import type { Run } from './useExperiment'

export function ExportPanel({ run, onSave }: { run: Run; onSave: (format: ReportFormat, fingerprints: boolean) => void }) {
  const [fingerprints, setFingerprints] = useState(false)
  const generated = run.payload.kind === 'test_data'
  return (
    <div role="group" aria-label="Export" className="space-y-2 border-t border-line px-3 py-2">
      <div className="flex flex-wrap items-center gap-2">
        <Button onClick={() => onSave('html', fingerprints)}>
          <FileText aria-hidden className="size-4" />
          Save as HTML
        </Button>
        <Button onClick={() => onSave('json', fingerprints)}>
          <FileJson aria-hidden className="size-4" />
          Save as JSON
        </Button>
        <p className="text-xs text-muted">JSON can be opened again to repeat the experiment.</p>
      </div>
      {!generated && (
        <label className="flex cursor-pointer items-start gap-2">
          <input
            type="checkbox"
            className="mt-0.5 accent-ore"
            checked={fingerprints}
            onChange={(event) => setFingerprints(event.target.checked)}
          />
          <span>
            Include fingerprints
            <span className="block text-xs text-muted">
              Hashes of the payload and result images. Anyone with the file could use them to check a guess of the payload.
            </span>
          </span>
        </label>
      )}
      <p className="text-xs text-muted">
        Contains the image name and hash, all settings, seeds and figures.
        {!generated &&
          ' The payload and its name are never included, but someone who also has the original image could still test guesses of a short message against the figures.'}
      </p>
    </div>
  )
}
