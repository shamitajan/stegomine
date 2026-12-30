import { crc32, deflateSync } from 'node:zlib'

const SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])

export function chunk(kind: string, data: Buffer): Buffer {
  const body = Buffer.concat([Buffer.from(kind, 'latin1'), data])
  const length = Buffer.alloc(4)
  length.writeUInt32BE(data.length)
  const checksum = Buffer.alloc(4)
  checksum.writeUInt32BE(crc32(body))
  return Buffer.concat([length, body, checksum])
}

function build(width: number, height: number, colorType: number, rows: Buffer, extra: Buffer[] = []): Buffer {
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header.set([8, colorType, 0, 0, 0], 8)
  return Buffer.concat([SIGNATURE, chunk('IHDR', header), ...extra, chunk('IDAT', deflateSync(rows)), chunk('IEND', Buffer.alloc(0))])
}

/** Colored stripes whose transparency grows from left to right, from 0 to 255. */
export function transparentPng(width = 256, height = 120): Buffer {
  const rows = Buffer.concat(
    Array.from({ length: height }, (_, y) =>
      Buffer.from([0, ...Array.from({ length: width }, (_, x) => [200, y, 90, Math.min(255, x)]).flat()]),
    ),
  )
  return build(width, height, 6, rows)
}

/** An image with a palette of 64 colors. */
export function palettePng(width = 200, height = 120, extra: Buffer[] = []): Buffer {
  const palette = Buffer.from(Array.from({ length: 64 }, (_, i) => [i * 4, 255 - i * 3, 80 + i]).flat())
  const rows = Buffer.concat(
    Array.from({ length: height }, (_, y) => Buffer.from([0, ...Array.from({ length: width }, (_, x) => (x * 3 + y * 7 + ((x * y) % 13)) % 64)])),
  )
  return build(width, height, 3, rows, [chunk('PLTE', palette), ...extra])
}

/** A landscape-like RGB test image: sky gradient, hills and a little texture. */
export function samplePng(width = 480, height = 320, bitDepth = 8, extra: Buffer[] = [], change = (_x: number, _y: number, value: number) => value, hidden = { rows: Buffer.alloc(0), stream: Buffer.alloc(0) }): Buffer {
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header.set([bitDepth, 2, 0, 0, 0], 8)
  const bytesPerPixel = (3 * bitDepth) / 8
  const rows = Buffer.alloc(height * (1 + width * bytesPerPixel))
  let position = 0
  for (let y = 0; y < height; y++) {
    rows[position++] = 0
    for (let x = 0; x < width; x++) {
      const near = y / height > 0.72 + 0.09 * Math.sin(x / 47)
      const far = y / height > 0.55 + 0.12 * Math.sin(x / 90 + 2)
      const grain = (x * 7 + y * 13 + ((x * y) % 11)) % 9
      const base = near ? [38, 62, 52] : far ? [72, 98, 110] : [120 + y / 3, 150 + y / 5, 190 - y / 6]
      for (const value of base) {
        rows[position++] = change(x, y, Math.min(255, Math.round(value + grain)))
        if (bitDepth === 16) rows[position++] = 0
      }
    }
  }
  return Buffer.concat([
    SIGNATURE,
    chunk('IHDR', header),
    ...extra,
    chunk('IDAT', Buffer.concat([deflateSync(Buffer.concat([rows, hidden.rows])), hidden.stream])),
    chunk('IEND', Buffer.alloc(0)),
  ])
}
