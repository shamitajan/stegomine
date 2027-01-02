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
| `POST /images/{id}/raw/search` | Try common layouts and list those with readable data |
| `POST /images/{id}/raw/search-text` | List readable text that starts anywhere else in the picture |
| `POST /images/{id}/raw/search-repeats` | List bits that are stored more than once, by rows and by columns |
| `POST /images/{id}/raw/preview` | Describe the bytes of one layout and show the first 256 |
| `POST /images/{id}/raw/file` | Save up to 10 MB of one layout as a `.bin` file |
| `GET /images/{id}/view` | PNG of a `channel` (`RGB`, `R`, `G`, `B`, or `A` for transparency) and optional `plane` (0 to 7) |
| `GET /images/{id}/pixels` | Exact values of a block, up to 64 × 64 (`left`, `top`, `size`) |
| `POST /compare` | Compare `original_id` with `suspect_id` |
| `GET /compare/view` | PNG of the differences. `mode` is `changed` or `amplified` |
| `POST /experiments` | Start an experiment on an open image. Returns statistics of the original |
| `POST /experiments/{id}/trials` | Run one configuration and return its figures |
| `GET /experiments/{id}`, `DELETE /experiments/{id}` | Read or remove the figures |
| `POST /experiments/{id}/export` | The figures as an HTML or JSON file |
| `POST /experiments/recipe` | Read an exported JSON file, and compare it with an experiment |
| `POST /reports` | Report for `image_id`, optional `original_id`, `format` `html` or `json` |

## Placement options

`embed` takes `channels`, `placement` and either `bits` (the lowest 1 to 4) or `planes` (1 to 4
numbers from 0 to 7, one form field each). With scattered placement, an optional `seed` of 16
lowercase hexadecimal digits repeats the same positions. `capacity` also accepts `bits` or `planes`.

## Analysis figures

`analyze`, experiments and JSON reports give the same figures. Since 1.2.0 each channel also has
`weighted`:

| Field | Meaning |
| --- | --- |
| `residual` | Mean squared distance between pixels and their prediction. Near 0 for flat drawings |
| `planes[].estimate` | Estimated share of replaced bits, for planes 0 to 5. Can be slightly below 0 or above 1 |
| `planes[].error` | Its standard error from random variation |
| `planes[].bands` | The estimate for up to 64 strips of rows, from top to bottom |
| `planes[].stretch` | The run of rows that stands out most: `start` and `end` as shares of the height, the share `inside` and `outside`, and the difference in standard errors (`strength`). It is given for every image, unusual or not |

Each finding has `places`: the `plane`, the `channels` and, for data stored in order, the rows from
`start` to `end`. The list is empty when nothing is unusual. No earlier field was changed or removed.

Since 1.5.0 every finding also has these fields. All older fields and levels are unchanged.

| Field | Meaning |
| --- | --- |
| `kind` | `confirmed`, `observation`, `statistical` or `estimate`, see [Kinds of evidence](analysis.md#kinds-of-evidence) |
| `size` | `low_bytes`, `high_bytes` and a sentence, beside some alarms. Otherwise null |
| `supported_by` | Titles of the other pixel tests that raise an alarm |
| `contradicted_by` | What turned an alarm into mixed signals |
| `reference` | How many ordinary images had the same level: `tested`, `reached`, `highest`, `highest_group` and a sentence. Null when not measured |

`vocabulary` holds the names and meanings of all levels and kinds. The level of a summary can now be `mixed`, which
earlier versions reported as `ordinary` or `no_result`. JSON reports have `"format_version": 2`. Reports without that
field come from 1.4.0 or older.

Since 1.4.0 `analyze`, experiments and JSON reports have `colors`, the check for colors that JPEG cannot
produce:

| Field | Meaning |
| --- | --- |
| `pixels`, `checked` | All pixels, and those in which no channel is 0 or 255 |
| `impossible` | Checked pixels with a color that no JPEG decoder produces |
| `gray` | Checked pixels with three equal values. Every gray is possible |
| `unevenness` | How much the share differs between parts of the picture, 0 when even. Null when there are too few to tell |
| `run` | The run of pixels that holds most of them: `start` and `end` as shares of the height, the share `inside` and `outside`, and `count`. Null when there is none |
| `distinct` | Number of different colors, or null when there are more than 256 |

JSON reports also hold how the areas of one color speak for or against an alarm: `flat` and `flat_changed` in
each plane count tiles of 4 by 4 pixels with one value and those that differ in this plane, and `untouched`
in `stretch` is the share of its rows without such changes.

Since 1.3.0 `analyze` and JSON reports also give:

- `transparency`: figures of the transparency channel, or null. `opaque`, `partial` and `clear` are shares of
  the pixels, `clear_colors` counts the colors that fully transparent pixels store, and `planes` has the
  same figures as a color channel
- `pixel_note`: why the pixel tests give no result, or null. It is set for images with a color palette

`pixels` also returns `alpha`, or null. `metadata` also has:

| Field | Meaning |
| --- | --- |
| `pixel_data.after_stream` | Bytes behind the compressed pixels, or null |
| `pixel_data.after_rows` | Expanded bytes below the last row, or null. `extra_rows` says how many rows they fill |
| `pixel_data.problem` | Why the pixel data could not be checked to its end, or null |
| `notes` | Unusual standard sections: `kind`, `issue` (`foreign`, `repeated` or `large`), `text` and `extra` |

Extra bytes, including `trailing`, have a `length`, `recognized_as`, the first 32 bytes as `preview_hex`,
and `complete`, which is false when reading stopped at a limit.

## Raw data

`raw/preview` and `raw/file` take JSON with `layout`, `offset` (bytes to skip) and `length` (at most
10,485,760 bytes):

| Field of `layout` | Meaning |
| --- | --- |
| `channels` | Reading order within a pixel, such as `RGB`, `BGR` or `A`. `A` needs a transparency channel |
| `planes` | Reading order within a sample, 1 to 8 different numbers. 0 is the lowest bit |
| `order` | `rows` or `columns` |
| `first_bit` | Which bit of a byte comes first, `highest` or `lowest` |
| `skip_bits` | 0 to 7 bits to skip before the first byte, 0 when it is missing |
| `end_marker` | True when every ninth bit marks the last byte, as in stepic |
| `seed` | 16 hexadecimal digits to read in the scattered order of STEGOMINE, behind its header |

`content.kind` is `complete` for a whole ZIP, PNG or gzip file whose own checksums match, `signature`
when only the start matches a known type, `text` when the start is readable, and `unknown`. Text that is whole
JSON is named "JSON data". `analyze`
returns the results of the search as `layouts`.

`raw/search-text` gives the same fields for text that starts later in the picture, and also `column` and `row` of
the pixel with its first bit, counted from 0. Send `layout` and `offset` of a result to `raw/preview` or `raw/file` to read it.
`analyze` returns these results as `texts`.

`raw/search-repeats` gives `layout` and `offset` of the first copy, `block_bits` (the length of one copy), `copies`, `share` (the part
of the layout that they fill), `evidence` in bits and `content` of one copy. `parts` lists up to 20 places with their first and last
pixel and their number of copies, and `part_count` counts all places. `analyze` returns the results by rows as `repeats`.

## Messages

Send a message to `embed` as a `file` part with `payload_type=text` to keep its line breaks
unchanged. A plain `text` field also works, but browsers rewrite line breaks in form fields.

## Experiments

Start with `image_id`, `payload_type` and the payload: `file` for a message (`text`) or a file, or
`payload_bytes` and `payload_seed` for `test_data`. Test data is random-looking and the same seed
always gives the same bytes. Each trial takes the settings of `embed`, except encryption, because
an encrypted payload is different every time. When a scattered trial has no `seed`, one is chosen
and returned.

A message or file must be sent again with each trial, because the service keeps only its hash.
Files are stored under the name `payload.bin`. To rebuild a trial's image, send the same payload,
name, settings and seed to `embed`. Its `pixels_sha256` then equals the trial's.

An experiment holds up to 12 trials. The service keeps the last 10 experiments for an hour after
their last use, and removes them together with their image.

### Export and repeat

`export` takes `format` and `fingerprints`. The JSON file has `"format": "stegomine-experiment"` and
`"format_version": 3`. It holds the image name and hashes, the settings, the seeds and all figures.
It never holds the payload or its name. Hashes of a message or file, and of the images that contain
it, are `null` unless `fingerprints` is true, because they let anyone with the file check a guess.
Someone who also has the original image could still test guesses of a short message against the
figures.

`recipe` takes the file, up to 2 MB, and an optional `experiment_id`. Unknown, missing or
out-of-range fields are refused. With an experiment, `differences` lists every figure that is not the
same. Pixels, counts and MSE must be equal. SSIM and chi-square values may differ by one millionth,
other decimals by one billionth. Times are never compared.

Files with format version 1, from STEGOMINE 1.1.0, and version 2, from 1.2.0 to 1.4.0, still open and repeat. They are compared by the
figures they hold, and by the results of tests whose rule has not changed since. Older
versions cannot read version 3.
