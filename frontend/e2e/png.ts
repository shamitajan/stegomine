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
