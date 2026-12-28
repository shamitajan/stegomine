export type Placement = 'sequential' | 'scattered'
export type PayloadKind = 'text' | 'file'

export interface Settings {
  channels: string
  bits: number
  placement: Placement
}

export interface Quality {
  mse: number
  psnr: number | null
  identical: boolean
  changed_pixels: number
  changed_samples: number
  total_pixels: number
  max_difference: number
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
  } | null
}

export interface DetectedPayload {
  index: number
  version: number
  settings: Settings
  encrypted: boolean
  payload_type: PayloadKind
  stored_bytes: number
}

export interface Detection {
  status: 'found' | 'damaged' | 'none'
  payloads: DetectedPayload[]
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

export interface Limits {
  version: string
  max_image_bytes: number
  max_image_pixels: number
  max_payload_bytes: number
  max_text_bytes: number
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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(BASE + path, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('offline', 'The STEGOMINE service is not responding. Check that it is running.')
  }
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) {
    throw new ApiError(
      body?.error?.code ?? 'unknown',
      body?.error?.message ?? 'The service returned an unexpected response.',
    )
  }
  return body as T
}

function postJson<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
}

export interface HideRequest extends Settings {
  payload: { kind: 'text'; text: string } | { kind: 'file'; file: File }
  password: string | null
}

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
    // As a form field, a message would have its line breaks rewritten by the browser.
    if (options.payload.kind === 'text') form.append('file', new Blob([options.payload.text], { type: 'text/plain' }))
    else form.append('file', options.payload.file)
    return request<ImageInfo>(`/images/${id}/embed`, { method: 'POST', body: form })
  },

  detect: (id: string) => postJson<Detection>(`/images/${id}/detect`, {}),

  extract: (id: string, password: string | null, index: number) =>
    postJson<Recovered>(`/images/${id}/extract`, { password, index }),

  fileUrl: (id: string, download = false) => `${BASE}/images/${id}/file${download ? '?download=true' : ''}`,
}
