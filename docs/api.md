# Local API

The service listens on `http://127.0.0.1:8000/api/v1`. Interactive documentation is not served.
Errors have one shape: `{"error": {"code", "message", "details"}}`.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Version and limits |
| `POST /images` | Open a PNG (form field `file`) |
| `GET /images`, `GET /images/{id}`, `DELETE /images/{id}` | List, read or remove images |
| `GET /images/{id}/file` | The exact PNG file. Add `?download=true` to save it |
| `POST /images/{id}/capacity` | Capacity for a set of options |
| `POST /images/{id}/embed` | Hide a payload and create a new image |
| `POST /images/{id}/detect` | Look for STEGOMINE payloads |
| `POST /images/{id}/extract` | Recover a payload |
| `POST /images/{id}/analyze` | Statistics, metadata, findings and a summary |
| `GET /images/{id}/view` | PNG of a `channel` (`RGB`, `R`, `G`, `B`) and optional `plane` (0 to 7) |
| `GET /images/{id}/pixels` | Exact values of a block, up to 64 × 64 (`left`, `top`, `size`) |
| `POST /compare` | Compare `original_id` with `suspect_id` |
| `GET /compare/view` | PNG of the differences. `mode` is `changed` or `amplified` |
| `POST /reports` | Report for `image_id`, optional `original_id`, `format` `html` or `json` |

`embed` takes `channels`, `placement` and either `bits` (the lowest 1 to 4) or `planes` (1 to 4
numbers from 0 to 7, one form field each). With scattered placement, an optional `seed` of 16
lowercase hexadecimal digits repeats the same positions. `capacity` also accepts `bits` or `planes`.

Send a message to `embed` as a `file` part with `payload_type=text` to keep its line breaks
unchanged. A plain `text` field also works, but browsers rewrite line breaks in form fields.
