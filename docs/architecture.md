# Architecture

```
Browser (React)                    Python service on 127.0.0.1
┌──────────────────────┐  HTTP     ┌───────────────────────────────────────┐
│ controls  viewer     │ ───────►  │ api: security, routes, schemas, store │
│ evidence  analysis   │ ◄───────  │   │                                   │
└──────────────────────┘           │   ├─ core: PNG checks, pixels, views  │
                                   │   ├─ stego: container, LSB, engine    │
                                   │   ├─ crypto: Argon2id, AES-256-GCM    │
                                   │   ├─ analysis: statistics, metadata   │
                                   │   ├─ forensics: comparison, reports   │
                                   │   └─ experiments: runner, test data   │
                                   └───────────────────────────────────────┘
```

## Backend (`backend/stegomine`)

| Part | Responsibility |
| --- | --- |
| `config.py` | Every limit, in one place |
| `errors.py` | The one error type whose messages may be shown to a user |
| `core/png.py` | Checks the PNG structure, checksums and limits before any decoding |
| `core/image.py` | Decodes a PNG once into read-only pixels, and writes new PNG files |
| `core/views.py` | Draws channels, bit planes and difference maps |
| `stego/container.py` | The payload format: header, body, digest |
| `stego/lsb.py` | Reads and writes bits, in order or scattered |
| `stego/raw.py` | Reads the bits of any layout as bytes, for data from other programs |
| `stego/engine.py` | Hide, detect and extract. Combines the two modules above |
| `crypto/cipher.py` | Key derivation and authenticated encryption |
| `analysis/statistics.py` | Measurements only |
| `analysis/transparency.py` | Measurements of the transparency channel, without a verdict |
| `analysis/weighted.py` | Replaced bits by plane and by rows, from one scan of a channel |
| `analysis/colors.py` | Colors that no JPEG decoder produces, and how they are distributed |
| `analysis/structure.py` | Exact checks for bytes that a PNG holds outside the picture |
| `analysis/content.py` | Describes such bytes without opening them |
| `analysis/layouts.py` | Tries common layouts and keeps those with readable data |
| `analysis/text_search.py` | Finds readable text that starts anywhere else in the picture |
| `analysis/repeats.py` | Finds bits that are stored more than once, also when nothing is known about the data |
| `analysis/text_pairs.py` | Generated table: which characters follow each other in text |
| `analysis/evidence.py` | The words for all results and kinds of evidence, size ranges, comparison with ordinary images |
| `analysis/rates.py` | Generated table: how often ordinary images reach each result |
| `analysis/findings.py` | What the measurements mean, with thresholds and wording |
| `forensics/compare.py` | MSE, PSNR, SSIM and changed bits |
| `forensics/html.py` | Escaped building blocks for HTML files |
| `forensics/report.py` | HTML and JSON reports |
| `experiments/payloads.py` | Repeatable test data |
| `experiments/export.py` | Exported files as strict models, JSON and HTML |
| `experiments/recipe.py` | Reads exported files and compares a repetition |
| `experiments/runner.py` | Runs one configuration and keeps only its figures |
| `api/` | Request checks, routes, response shapes and the in-memory image store |

`backend/tools/benchmark` measures detection and is not part of the running service. See
[Detection benchmark](benchmark.md).

The engines know nothing about HTTP, so each can be tested and used alone.

**Life of an image.** The service checks the structure, decodes the pixels once and keeps them in
memory under a random identifier. Every engine reads the same read-only array. Hiding creates a
new image, and the new file is decoded again before it is offered, which proves that it opens.
Analysis results are kept with the image, so the workspace and reports always agree.

**Memory.** Large steps run at most two at a time. The store holds up to 20 images or 512 MB,
drops the oldest first, and removes images an hour after their last use.

## Frontend (`frontend/src`)

| Part | Responsibility |
| --- | --- |
| `App.tsx` | Layout, and which operation and view are active |
| `workspace/` | The open images, running tasks, session history and comparison |
| `controls/` | Image slots and the Hide, Extract and Analyze forms |
| `playground/` | Configuration list, running experiments and their results |
| `viewer/` | Zoom, comparison views, channel and bit-plane choice, pixel values |
| `evidence/` | Capacity, payloads, findings, statistics and metadata |
| `analysis/` | Charts. Loaded only after the first analysis |
| `api/client.ts` | Every request, with its types |

The interface calculates no results of its own. Every figure comes from the service.
