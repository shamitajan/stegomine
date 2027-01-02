export type Placement = 'sequential' | 'scattered'
export type PayloadKind = 'text' | 'file'

export type Channel = 'R' | 'G' | 'B'
export type ReportFormat = 'html' | 'json'
export type DifferenceMode = 'changed' | 'amplified'

export interface Settings {
  channels: string
  bits: number
  /** The bit planes used, highest first. */
  planes: number[]
  placement: Placement
}

export interface Quality {
  mse: number
  psnr: number | null
  ssim: number | null
  identical: boolean
  changed_pixels: number
  changed_samples: number
  total_pixels: number
  max_difference: number
  changed_region: { left: number; top: number; width: number; height: number } | null
  /** Changed pixels in bits 0 to 7 of each channel. */
  changed_bits: Record<Channel, number[]>
  channels: Record<Channel, { mse: number; psnr: number | null; ssim: number | null }>
}

export interface ImageInfo {
  id: string
  filename: string
  created_at: string
  width: number
  height: number
  file_bytes: number
  sha256: string
  bit_depth: number
  color_mode: string
  has_alpha: boolean
  converted_to_rgb: boolean
  trailing_bytes: number
  embed: {
    source_id: string
    settings: Settings
    encrypted: boolean
    payload_type: PayloadKind
    payload_bytes: number
    capacity_bytes: number
    quality: Quality
    /** Identifies the image content, whatever file it is stored in. */
    pixels_sha256: string
  } | null
}

export interface DetectedPayload {
  index: number
  version: number
  settings: Settings
  encrypted: boolean
  payload_type: PayloadKind
  stored_bytes: number
  /** Scatter seed in hexadecimal, or null when sequential. */
  seed: string | null
}

export interface Detection {
  status: 'found' | 'damaged' | 'unsupported' | 'none'
  payloads: DetectedPayload[]
}

export interface ChannelStatistics {
  channel: Channel
  histogram: number[]
  minimum: number
  maximum: number
  mean: number
  deviation: number
  distinct_values: number
  entropy: number
  planes: { plane: number; ones: number; transitions: number | null; entropy: number }[]
  chi_square: { portion: number; p_value: number | null }[]
  sample_pair_estimate: number | null
  /** Experimental estimates for bits 0 to 7. */
  plane_pair_estimates: (number | null)[]
  /** Weighted stego-image analysis of bits 0 to 5. */
  weighted: {
    residual: number | null
    planes: {
      plane: number
      /** Estimated share of replaced bits. It can be a little below 0 or above 1. */
      estimate: number | null
      error: number | null
      /** The estimate for equal strips from top to bottom. */
      bands: (number | null)[]
      /** The run of rows that stands out most, whether or not it is unusual. */
      stretch: { start: number; end: number; inside: number; outside: number; strength: number } | null
    }[]
  }
}

/** Colors that opening a JPEG file cannot produce. */
export interface Colors {
  pixels: number
  /** Pixels in which no channel is 0 or 255. */
  checked: number
  impossible: number
  gray: number
  unevenness: number | null
  run: { start: number; end: number; inside: number; outside: number; count: number } | null
}

/** Where a finding points. Rows are shares of the image height. */
export interface Place {
  plane: number
  channels: Channel[]
  start: number | null
  end: number | null
}

export type Level = 'confirmed' | 'suspected' | 'anomaly' | 'mixed' | 'ordinary' | 'no_result'

export interface Finding {
  id: string
  level: Level
  title: string
  measured: string
  rule: string
  meaning: string
  innocent_explanation: string
  places: Place[]
  /** What the finding is based on, whatever its level. */
  kind: EvidenceKind
  /** How much data would explain an alarm. */
  size: { low_bytes: number; high_bytes: number; text: string } | null
  supported_by: string[]
  contradicted_by: string[]
  /** How often ordinary images reach the same result. */
  reference: Reference | null
  /** Why the result is not an alarm, or which part of the alarm does not count. */
  reasons: Reason[]
  /** Findings that are not independent of this one. */
  related: { finding: string; kind: LinkKind; text: string; places: Place[] }[]
  /** Values of a pixel test and their limits. */
  measurements: { plane: number; channel: Channel; value: number; limit: number; reached: boolean }[]
  /** How often a search finds something in unchanged images. */
  false_finds: Reference | null
  /** Where the finding is shown. It follows from the level and the kind. */
  group: Group
  rule_version: number
}

export interface Reference {
  tested: number
  reached: number
  highest: number
  highest_group: string
  text: string
}

export interface Reason {
  kind: ReasonKind
  source: string
  text: string
  plane: number | null
  channels: Channel[]
  start: number | null
  end: number | null
  /** The place in words, or empty for the whole image. */
  where: string
}

export type Group = 'confirmed' | 'observations' | 'statistics' | 'estimates' | 'inconclusive' | 'nothing_found'
export type ReasonKind = 'against' | 'incomplete' | 'not_counted' | 'unsuitable' | 'no_limit'
export type LinkKind = 'same_measurement' | 'requires' | 'same_data'

/** Separate lines of evidence and what stays open. There is no score. */
export interface Overview {
  lines: { id: string; title: string; level: Level; group: Group; text: string; findings: string[] }[]
  disagreements: string[]
  notes: string[]
  not_examined: string[]
  limits: string[]
}

export type EvidenceKind = 'confirmed' | 'observation' | 'statistical' | 'estimate'

export interface Term {
  label: string
  short: string
  meaning: string
}

/** The names of levels and kinds of evidence. The interface has no names of its own. */
export interface Vocabulary {
  levels: Record<Level, Term>
  kinds: Record<EvidenceKind, Term>
  groups: Record<Group, Term>
  reasons: Record<ReasonKind, Term>
  links: Record<LinkKind, Term>
  /** Names of the details of a finding. */
  notes: Record<'size' | 'supported_by' | 'reasons' | 'related' | 'reference' | 'false_finds' | 'measurements', Term>
}

/** Bytes found outside the picture. `complete` is false when reading stopped at a limit. */
export interface ExtraBytes {
  length: number
  recognized_as: string | null
  preview_hex: string
  complete: boolean
}

export interface Metadata {
  chunks: { kind: string; description: string | null; count: number; total_bytes: number }[]
  entries: { source: string; name: string; value: string; truncated: boolean }[]
  entries_omitted: number
  trailing: ExtraBytes | null
  /** What the pixel sections hold besides the picture. */
  pixel_data: { after_stream: ExtraBytes | null; after_rows: ExtraBytes | null; extra_rows: number; problem: string | null }
  notes: { kind: string; issue: 'foreign' | 'repeated' | 'large'; text: string; extra: ExtraBytes | null }[]
}

/** How bits are arranged in the pixels. Channels and planes are in reading order. */
export interface Layout {
  channels: string
  planes: number[]
  order: 'rows' | 'columns'
  first_bit: 'highest' | 'lowest'
  /** Every ninth bit says whether the byte before it was the last one. */
  end_marker: boolean
  /** Bits in front of the first byte, 0 to 7. */
  skip_bits: number
}

/**
 * complete: a whole file whose own checksums match. signature: only the start matches.
 * text: the start is readable.
 */
export interface Content {
  kind: 'complete' | 'signature' | 'text' | 'unknown'
  name: string | null
  length: number | null
}

export interface LayoutHit {
  layout: Layout
  offset: number
  content: Content
  preview: string
}

/** Text that starts after the first pixel of a layout. Column and row count from 0. */
export interface TextHit extends LayoutHit {
  column: number
  row: number
}

/** Bits that are stored more than once. Columns and rows count from 0. */
export interface RepeatHit {
  layout: Layout
  offset: number
  block_bits: number
  copies: number
  /** At most 20 places. `part_count` counts all of them. */
  parts: { column: number; row: number; end_column: number; end_row: number; copies: number }[]
  part_count: number
  share: number
  evidence: number
  content: Content
}

export interface RawRequest {
  layout: Layout & { seed: string | null }
  offset: number
  length?: number
}

export interface RawPreview {
  capacity_bytes: number
  available_bytes: number
  content: Content
  preview_hex: string
  /** One character for each byte. */
  preview_text: string
  /** The same start as text in any script. */
  readable: string | null
}

/** Measurements of the transparency channel. Shares run from 0 to 1. */
export interface Transparency {
  histogram: number[]
  minimum: number
  maximum: number
  distinct_values: number
  entropy: number
  opaque: number
  partial: number
  clear: number
  /** How many different colors the fully transparent pixels store. */
  clear_colors: number
  planes: { plane: number; ones: number; transitions: number | null; entropy: number }[]
}

export interface Analysis {
  notice: string
  summary: { level: Level; title: string; text: string }
  overview: Overview
  findings: Finding[]
  channels: ChannelStatistics[]
  colors: Colors
  metadata: Metadata
  layouts: LayoutHit[]
  texts: TextHit[]
  repeats: RepeatHit[]
  transparency: Transparency | null
  /** Why the pixel tests give no result, or null when they apply. */
  pixel_note: string | null
  vocabulary: Vocabulary
}

export interface PixelBlock {
  left: number
  top: number
  width: number
  height: number
  rows: [number, number, number][][]
  /** Null without transparency. */
  alpha: number[][] | null
}

export interface Recovered {
  payload: DetectedPayload
  integrity: 'verified'
  authenticated: boolean
  filename: string | null
  size_bytes: number
  sha256: string
  text: string | null
  content_base64: string
}

export interface Capacity {
  maximum_bytes: number
  overhead_bytes: number
  total_bytes: number
  limit_bytes: number
}

export type TestPayload = { kind: 'test_data'; bytes: number; seed: string }
export type ContentPayload = { kind: 'text'; text: string } | { kind: 'file'; file: File }

export interface Trial {
  number: number
  settings: Settings
  seed: string | null
  payload_bytes: number
  capacity_bytes: number
  quality: Quality
  channels: ChannelStatistics[]
  findings: Finding[]
  /** Tests whose alarm or mixed signals the unchanged image already had. */
  in_original: string[]
  recovered: boolean
  embed_ms: number
  extract_ms: number
  pixels_sha256: string
}

export interface Experiment {
  id: string
  image_id: string
  filename: string
  payload: { kind: 'text' | 'file' | 'test_data'; size_bytes: number; seed: string | null }
  notice: string
  /** What the Playground does not search. */
  scope: string
  /** Measurements of the unchanged image. */
  channels: ChannelStatistics[]
  findings: Finding[]
  trials: Trial[]
  vocabulary: Vocabulary
}

export interface Difference {
  /** Position in the file, or null for the original image and the payload. */
  trial: number | null
  figure: string
  expected: string
  found: string
}

/** A result that differs from the file only because the rules of a test changed since. */
export interface RuleChange {
  trial: number | null
  finding: string
  title: string
  recorded: Level
  recalculated: Level
  /** The planes, channels or rows differ, which can happen at the same level. */
  places_differ: boolean
}

/** A finding as an exported file holds it. Older versions hold fewer fields. */
export type RecordedFinding = Pick<Finding, 'id' | 'level' | 'title' | 'measured'> & Partial<Finding>

/** What an exported file says about an experiment. */
export interface Recipe {
  created_at: string
  tool_version: string
  format_version: number
  /** The whole file. Its results are never calculated again. */
  recorded: {
    original: { findings: RecordedFinding[] }
    trials: { number: number; settings: Settings; seed: string | null; findings: RecordedFinding[] }[]
  }
  image: { filename: string; width: number; height: number; sha256: string; pixels_sha256: string }
  payload: { kind: 'text' | 'file' | 'test_data'; size_bytes: number; seed: string | null; sha256: string | null }
  trials: { settings: Settings; seed: string | null }[]
  /** Null until a repetition is compared. */
  differences: Difference[] | null
  /** Null until a repetition is compared. */
  rule_changes: RuleChange[] | null
  vocabulary: Vocabulary
}

export interface Limits {
  version: string
  max_image_bytes: number
  max_image_pixels: number
  max_payload_bytes: number
  max_text_bytes: number
  max_trials: number
  min_password_chars: number
  image_ttl_seconds: number
}

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

const BASE = '/api/v1'
const UNEXPECTED = 'The service returned an unexpected response.'

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(BASE + path, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('offline', 'The STEGOMINE service is not responding. Check that it is running.')
  }
  if (response.ok) return response
  const body = await response.json().catch(() => null)
  throw new ApiError(body?.error?.code ?? 'unknown', body?.error?.message ?? UNEXPECTED)
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init)
  if (response.status === 204) return undefined as T
  return response.json().catch(() => {
    throw new ApiError('unknown', UNEXPECTED)
  })
}

const json = (body: unknown, signal?: AbortSignal): RequestInit => ({
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify(body),
  signal,
})

const postJson = <T>(path: string, body: unknown, signal?: AbortSignal) => request<T>(path, json(body, signal))

async function download(path: string, body: unknown, fallback: string) {
  const response = await send(path, json(body))
  const name = response.headers.get('content-disposition')?.split("filename*=UTF-8''")[1]
  return { name: name ? decodeURIComponent(name) : fallback, blob: await response.blob() }
}

export interface HideRequest extends Omit<Settings, 'planes'> {
  payload: ContentPayload
  password: string | null
}

// As a form field, a message would have its line breaks rewritten by the browser.
const contentOf = (payload: ContentPayload) =>
  payload.kind === 'text' ? new Blob([payload.text], { type: 'text/plain' }) : payload.file

export const api = {
  health: () => request<Limits>('/health'),

  upload(file: File) {
    const form = new FormData()
    form.append('file', file)
    return request<ImageInfo>('/images', { method: 'POST', body: form })
  },

  list: () => request<ImageInfo[]>('/images'),

  remove: (id: string) => request<void>(`/images/${id}`, { method: 'DELETE' }),

  capacity: (
    id: string,
    options: { channels: string; bits: number; encrypt: boolean; filename: string },
    signal: AbortSignal,
  ) => postJson<Capacity>(`/images/${id}/capacity`, options, signal),

  hide(id: string, options: HideRequest) {
    const form = new FormData()
    form.append('payload_type', options.payload.kind)
    form.append('channels', options.channels)
    form.append('bits', String(options.bits))
    form.append('placement', options.placement)
    form.append('encrypt', String(options.password !== null))
    if (options.password !== null) form.append('password', options.password)
    form.append('file', contentOf(options.payload))
    return request<ImageInfo>(`/images/${id}/embed`, { method: 'POST', body: form })
  },

  detect: (id: string) => postJson<Detection>(`/images/${id}/detect`, {}),

  extract: (id: string, password: string | null, index: number) =>
    postJson<Recovered>(`/images/${id}/extract`, { password, index }),

  analyze: (id: string) => postJson<Analysis>(`/images/${id}/analyze`, {}),

  compare: (originalId: string, suspectId: string, signal: AbortSignal) =>
    postJson<Quality>('/compare', { original_id: originalId, suspect_id: suspectId }, signal),

  startExperiment(imageId: string, payload: ContentPayload | TestPayload, signal: AbortSignal) {
    const form = new FormData()
    form.append('image_id', imageId)
    form.append('payload_type', payload.kind)
    if (payload.kind === 'test_data') {
      form.append('payload_bytes', String(payload.bytes))
      form.append('payload_seed', payload.seed)
    } else form.append('file', contentOf(payload))
    return request<Experiment>('/experiments', { method: 'POST', body: form, signal })
  },

  runTrial(id: string, settings: Settings, seed: string, payload: ContentPayload | TestPayload, signal: AbortSignal) {
    const form = new FormData()
    form.append('channels', settings.channels)
    for (const plane of settings.planes) form.append('planes', String(plane))
    form.append('placement', settings.placement)
    if (settings.placement === 'scattered') form.append('seed', seed)
    // The service does not keep the content between trials.
    if (payload.kind !== 'test_data') form.append('file', contentOf(payload))
    return request<Trial>(`/experiments/${id}/trials`, { method: 'POST', body: form, signal })
  },

  /** Make the image of a trial again, with the same payload, settings and seed. */
  rebuild(imageId: string, settings: Settings, seed: string | null, payload: ContentPayload | TestPayload) {
    const form = new FormData()
    form.append('payload_type', payload.kind)
    form.append('channels', settings.channels)
    for (const plane of settings.planes) form.append('planes', String(plane))
    form.append('placement', settings.placement)
    if (seed) form.append('seed', seed)
    if (payload.kind === 'test_data') {
      form.append('payload_bytes', String(payload.bytes))
      form.append('payload_seed', payload.seed)
    } else form.append('file', contentOf(payload), 'payload.bin') // Experiments use this name for every file.
    return request<ImageInfo>(`/images/${imageId}/embed`, { method: 'POST', body: form })
  },

  removeExperiment: (id: string) => request<void>(`/experiments/${id}`, { method: 'DELETE' }),

  pixels: (id: string, left: number, top: number, size: number) =>
    request<PixelBlock>(`/images/${id}/pixels?left=${left}&top=${top}&size=${size}`),

  readRecipe(file: Blob, experimentId: string | null) {
    const form = new FormData()
    form.append('file', file)
    if (experimentId) form.append('experiment_id', experimentId)
    return request<Recipe>('/experiments/recipe', { method: 'POST', body: form })
  },

  searchLayouts: (id: string) => postJson<LayoutHit[]>(`/images/${id}/raw/search`, {}),
  searchTexts: (id: string) => postJson<TextHit[]>(`/images/${id}/raw/search-text`, {}),
  searchRepeats: (id: string) => postJson<RepeatHit[]>(`/images/${id}/raw/search-repeats`, {}),

  rawPreview: (id: string, options: RawRequest, signal: AbortSignal) =>
    postJson<RawPreview>(`/images/${id}/raw/preview`, options, signal),

  rawFile: (id: string, options: RawRequest) => download(`/images/${id}/raw/file`, options, 'raw.bin'),

  exportExperiment: (id: string, format: ReportFormat, fingerprints: boolean) =>
    download(`/experiments/${id}/export`, { format, fingerprints }, `experiment.${format}`),

  report: (id: string, originalId: string | null, format: ReportFormat) =>
    download('/reports', { image_id: id, original_id: originalId, format }, `report.${format}`),

  viewUrl: (id: string, channel: string, plane: number | null) =>
    `${BASE}/images/${id}/view?channel=${channel}${plane === null ? '' : `&plane=${plane}`}`,

  differenceUrl: (originalId: string, suspectId: string, mode: DifferenceMode) =>
    `${BASE}/compare/view?original_id=${originalId}&suspect_id=${suspectId}&mode=${mode}`,

  fileUrl: (id: string, download = false) => `${BASE}/images/${id}/file${download ? '?download=true' : ''}`,
}
