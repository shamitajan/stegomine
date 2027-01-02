import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type Content, type Layout, type LayoutHit, type RawPreview, type RepeatHit, type TextHit } from '../api/client'
import { Button, Field, inputClass, Problem, Section, Segmented } from '../ui/controls'
import { bytes, CHANNEL_NAMES, count } from '../ui/format'
import { saveBlob } from '../ui/save'
import { messageOf, type Case } from '../workspace/useCase'

interface Draft {
  channels: string
  reversed: boolean
  planes: number[]
  highestFirst: boolean
  order: Layout['order']
  first_bit: Layout['first_bit']
  end_marker: boolean
  skip_bits: string
  seed: string
  offset: string
  length: string
}

const START: Draft = {
  channels: 'RGB', reversed: false, planes: [0], highestFirst: true, order: 'rows', first_bit: 'highest',
  end_marker: false, skip_bits: '0', seed: '', offset: '0', length: '',
}

const wholeNumber = (text: string) => (/^\d{1,12}$/.test(text.trim()) ? Number(text) : null)

function requestOf(draft: Draft) {
  const backwards = [...draft.channels].reverse().join('')
  const planes = [...draft.planes].sort((a, b) => (draft.highestFirst ? b - a : a - b))
  return {
    layout: {
      channels: draft.reversed ? backwards : draft.channels,
      planes,
      order: draft.order,
      first_bit: draft.first_bit,
      end_marker: draft.end_marker,
      skip_bits: Number(draft.skip_bits),
      seed: draft.seed.trim().toLowerCase() || null,
    },
    offset: wholeNumber(draft.offset) ?? 0,
  }
}

/** What keeps the settings from being read, in words. */
function draftProblem(draft: Draft): string | null {
  if (!draft.channels) return 'Choose at least one channel.'
  if (!draft.planes.length) return 'Choose at least one bit plane.'
  if (!/^[0-7]$/.test(draft.skip_bits.trim())) return 'Bits to skip must be a number from 0 to 7.'
  if (wholeNumber(draft.offset) === null) return 'Bytes to skip must be a whole number.'
  if (draft.length.trim() && !wholeNumber(draft.length)) return 'Bytes to save must be a whole number above 0.'
  if (draft.seed.trim() && !/^[0-9a-f]{16}$/i.test(draft.seed.trim())) return 'A seed has 16 characters: 0 to 9 and a to f.'
  return null
}

type Hit = LayoutHit | TextHit | RepeatHit

function fromHit(hit: Hit): Draft {
  const { channels, planes, ...rest } = hit.layout
  const sorted = [...'RGBA'].filter((name) => channels.includes(name)).join('')
  return {
    ...START,
    ...rest,
    skip_bits: String(rest.skip_bits),
    seed: '',
    channels: sorted,
    reversed: channels.length > 1 && channels !== sorted,
    planes,
    highestFirst: planes.length < 2 || planes[0]! > planes[1]!,
    offset: String(hit.offset),
    length: 'parts' in hit
      ? String(Math.ceil(hit.block_bits / 8))
      : hit.content.length ? String(hit.content.length) : '',
  }
}

function summary(hits: Hit[]): string {
  const repeats = hits.filter((hit) => 'parts' in hit).length
  const texts = hits.filter((hit) => 'row' in hit).length
  const starts = hits.length - texts - repeats
  return [
    starts && `${count(starts)} ${starts === 1 ? 'layout' : 'layouts'} with readable data.`,
    texts && `${count(texts)} ${texts === 1 ? 'text' : 'texts'} at another position.`,
    repeats && `${count(repeats)} ${repeats === 1 ? 'place' : 'places'} with bits that are stored more than once.`,
  ].filter(Boolean).join(' ')
}

function describe(content: Content): { title: string; text: string } {
  const size = content.length ? bytes(content.length) : ''
  return {
    complete: { title: `Complete ${content.name}, ${size}`, text: 'The file is whole and its own checksums match.' },
    signature: { title: `Recognized start: ${content.name}`, text: 'Only the start matches. The rest is not confirmed.' },
    text: { title: `${content.name ?? 'Readable text'}, ${size}`, text: 'The start reads like text. This can happen by chance.' },
    unknown: { title: 'Nothing recognized', text: 'The bytes match no known file type and do not read like text.' },
  }[content.kind]
}

function times(copies: number): string {
  return `${count(Math.round(copies * 10) / 10)} times`
}

function titleOf(hit: Hit): string {
  if (!('parts' in hit)) return describe(hit.content).title
  const size = hit.block_bits % 8 ? `${count(hit.block_bits)} bits` : bytes(hit.block_bits / 8)
  return `Repeated bits: ${size}, ${times(hit.copies)}`
}

function placeOf(hit: Hit): string {
  if ('row' in hit) return `, from column ${count(hit.column)} and row ${count(hit.row)}`
  if (!('parts' in hit)) return ''
  const first = hit.parts[0]!
  const more = hit.part_count > 1 ? `, and in ${count(hit.part_count - 1)} more ${hit.part_count === 2 ? 'place' : 'places'}` : ''
  return `, from column ${count(first.column)} and row ${count(first.row)} to column ${count(first.end_column)} and row ${count(first.end_row)}${more}`
}

/** Reads the bits of any layout as bytes, for data that other programs stored. */
export function RawData({ state }: { state: Case }) {
  const image = state.images.suspect!.image
  const [hits, setHits] = useState<Hit[] | null>(null)
  const [searching, setSearching] = useState(false)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [problem, setProblem] = useState<string | null>(null)

  const search = async () => {
    setSearching(true)
    setProblem(null)
    try {
      const starts = await api.searchLayouts(image.id)
      const texts = await api.searchTexts(image.id)
      const found: Hit[] = [...starts, ...texts, ...(await api.searchRepeats(image.id))]
      setHits(found)
      if (found[0]) setDraft(fromHit(found[0]))
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setSearching(false)
    }
  }

  return (
    <Section title="Raw data">
      <p className="text-muted">Read data that another program may have stored without encryption.</p>
      <Button className="w-full" busy={searching} onClick={() => void search()}>
        {!searching && <Search aria-hidden className="size-4" />}
        {searching ? 'Searching' : 'Search common layouts'}
      </Button>
      {problem && <Problem>{problem}</Problem>}
      {hits && (
        <div role="status">
          {hits.length === 0
            ? 'No common layout starts with a known file type or holds readable text, and no repeated bits were found. Other layouts, scattered text and encrypted data are not found this way.'
            : summary(hits)}
        </div>
      )}
      {hits && hits.length > 0 && (
        <ul className="space-y-1.5">
          {hits.map((hit, index) => (
            <li key={index}>
              <button
                type="button"
                className="w-full rounded border border-line-strong/60 bg-ground px-2.5 py-1.5 text-left hover:border-line-strong"
                onClick={() => setDraft(fromHit(hit))}
              >
                <span className="block font-medium">{titleOf(hit)}</span>
                <span className="block text-xs text-muted">
                  {hit.layout.channels}, {hit.layout.planes.length > 1 ? 'planes' : 'plane'} {hit.layout.planes.join(', ')}, {hit.layout.order}
                  {placeOf(hit)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {hits && image.color_mode === 'palette' && (
        <p className="text-xs text-muted">Repeated bits are not searched in an image with a color palette.</p>
      )}
      {hits?.some((hit) => 'parts' in hit) && (
        <p className="text-xs text-muted">
          Repeated bits do not prove hidden data. Watermarks, copied parts and editing programs can leave them too.
        </p>
      )}
      {draft ? (
        <Settings image={image} draft={draft} onChange={(next) => setDraft({ ...draft, ...next })} />
      ) : (
        <Button className="w-full" onClick={() => setDraft(START)}>Choose a layout yourself</Button>
      )}
    </Section>
  )
}

function Settings({ image, draft, onChange }: { image: { id: string; has_alpha: boolean }; draft: Draft; onChange: (next: Partial<Draft>) => void }) {
  const invalid = draftProblem(draft)
  return (
    <>
      {invalid ? <Problem>{invalid}</Problem> : <Preview id={image.id} draft={draft} />}
      <Field label="Channels">
        <Toggles
          options={[...(image.has_alpha ? 'RGBA' : 'RGB')].map((name) => ({ value: name, label: name, name: `Read ${CHANNEL_NAMES[name]!.toLowerCase()}` }))}
          chosen={[...draft.channels]}
          onChange={(names) => onChange({ channels: [...'RGBA'].filter((name) => names.includes(name)).join('') })}
        />
      </Field>
      {draft.channels.length > 1 && (
        <Segmented
          label="Channel order"
          value={draft.reversed ? 'last' : 'first'}
          options={[
            { value: 'first', label: draft.channels },
            { value: 'last', label: [...draft.channels].reverse().join('') },
          ]}
          onChange={(value) => onChange({ reversed: value === 'last' })}
        />
      )}
      <Field label="Bit planes" hint="Plane 0 is the lowest bit.">
        <Toggles
          options={[0, 1, 2, 3, 4, 5, 6, 7].map((plane) => ({ value: plane, label: String(plane), name: `Read plane ${plane}` }))}
          chosen={draft.planes}
          onChange={(planes) => onChange({ planes })}
        />
      </Field>
      {draft.planes.length > 1 && (
        <Segmented
          label="Plane order"
          value={draft.highestFirst ? 'highest' : 'lowest'}
          options={[
            { value: 'highest', label: 'Highest plane first' },
            { value: 'lowest', label: 'Lowest plane first' },
          ]}
          onChange={(value) => onChange({ highestFirst: value === 'highest' })}
        />
      )}
      <Field label="Direction">
        <Segmented
          label="Direction"
          value={draft.order}
          options={[
            { value: 'rows', label: 'By rows' },
            { value: 'columns', label: 'By columns' },
          ]}
          onChange={(order) => onChange({ order })}
        />
      </Field>
      <Field label="First bit of each byte">
        <Segmented
          label="First bit of each byte"
          value={draft.first_bit}
          options={[
            { value: 'highest', label: 'Highest' },
            { value: 'lowest', label: 'Lowest' },
          ]}
          onChange={(first_bit) => onChange({ first_bit })}
        />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <label className="space-y-1.5">
          <span className="block text-muted">Bytes to skip</span>
          <input className={inputClass} inputMode="numeric" value={draft.offset} onChange={(event) => onChange({ offset: event.target.value })} />
        </label>
        <label className="space-y-1.5">
          <span className="block text-muted">Bytes to save</span>
          <input className={inputClass} inputMode="numeric" placeholder="All" value={draft.length} onChange={(event) => onChange({ length: event.target.value })} />
        </label>
      </div>
      <details open={draft.end_marker || draft.seed !== '' || draft.skip_bits.trim() !== '0'}>
        <summary className="text-muted hover:text-ink">Special formats</summary>
        <div className="mt-2 space-y-3">
          <label className="flex items-start gap-2">
            <input type="checkbox" className="mt-1 accent-ore" checked={draft.end_marker} onChange={(event) => onChange({ end_marker: event.target.checked })} />
            <span>Every ninth bit marks the last byte, as in stepic</span>
          </label>
          <label className="block space-y-1.5">
            <span className="block text-muted">Bits to skip before the first byte, 0 to 7</span>
            <input className={inputClass} inputMode="numeric" value={draft.skip_bits} onChange={(event) => onChange({ skip_bits: event.target.value })} />
          </label>
          <label className="block space-y-1.5">
            <span className="block text-muted">Scattered with this STEGOMINE seed</span>
            <input className={`${inputClass} font-mono`} placeholder="16 characters" value={draft.seed} onChange={(event) => onChange({ seed: event.target.value })} />
          </label>
        </div>
      </details>
    </>
  )
}

function Toggles<T extends string | number>({ options, chosen, onChange }: { options: { value: T; label: string; name: string }[]; chosen: T[]; onChange: (chosen: T[]) => void }) {
  return (
    <div className="flex gap-1">
      {options.map(({ value, label, name }) => {
        const on = chosen.includes(value)
        return (
          <button
            key={value}
            type="button"
            aria-label={name}
            aria-pressed={on}
            className={`min-h-8 flex-1 rounded border ${on ? 'border-ore bg-raised font-medium' : 'border-line text-muted hover:border-line-strong'}`}
            onClick={() => onChange(on ? chosen.filter((item) => item !== value) : [...chosen, value])}
          >
            {label}
          </button>
        )
      })}
    </div>
  )
}

function Preview({ id, draft }: { id: string; draft: Draft }) {
  const key = JSON.stringify(requestOf(draft))
  const [result, setResult] = useState<{ key: string; preview: RawPreview | null; problem: string | null } | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const abort = new AbortController()
    // Typing a number should not send a request for every digit.
    const timer = setTimeout(() => {
      api.rawPreview(id, JSON.parse(key), abort.signal).then(
        (preview) => setResult({ key, preview, problem: null }),
        (error) => {
          if (!abort.signal.aborted) setResult({ key, preview: null, problem: messageOf(error) })
        },
      )
    }, 150)
    return () => {
      clearTimeout(timer)
      abort.abort()
    }
  }, [id, key])

  if (result?.key !== key) return <p className="text-muted">Reading</p>
  if (!result.preview) return <Problem>{result.problem}</Problem>
  const { preview } = result
  const { title, text } = describe(preview.content)
  const wanted = Math.min(wholeNumber(draft.length) ?? preview.available_bytes, preview.available_bytes)
  const values = preview.preview_hex.split(' ')
  // Letters outside of ASCII take several bytes, so the columns below show dots for them.
  const other = preview.content.length && /[^\x00-\x7f]/.test(preview.readable ?? '')
    ? new TextDecoder().decode(new TextEncoder().encode(preview.readable!).slice(0, preview.content.length))
    : null
  const rows = Array.from({ length: Math.ceil(values.length / 8) }, (_, row) => row * 8)

  const save = async () => {
    setSaving(true)
    try {
      const { name, blob } = await api.rawFile(id, { ...JSON.parse(key), length: wanted })
      saveBlob(blob, name)
    } catch (error) {
      setResult({ key, preview: null, problem: messageOf(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <section aria-label="Preview" className="space-y-2">
      <div className="rounded border border-line-strong/60 bg-ground p-3">
        <p className="font-medium">{title}</p>
        <p className="text-xs text-muted">{text}</p>
        {other && <p className="mt-1 max-h-24 overflow-auto break-words">{other}</p>}
      </div>
      <div tabIndex={0} role="group" aria-label="First bytes" className="max-h-44 overflow-auto rounded border border-line bg-ground p-2 font-mono text-[11px] whitespace-pre">
        {rows.map((row) => (
          <div key={row}>
            <span>{values.slice(row, row + 8).join(' ').padEnd(24)}</span>
            <span className="text-muted">{preview.preview_text.slice(row, row + 8)}</span>
          </div>
        ))}
      </div>
      <Button className="w-full" busy={saving} onClick={() => void save()}>
        Save {bytes(wanted)} as a .bin file
      </Button>
      <p className="text-xs text-muted">
        This layout holds {bytes(preview.capacity_bytes)}. STEGOMINE never opens or runs the data. Check it for harmful
        content before you open it.
      </p>
    </section>
  )
}
