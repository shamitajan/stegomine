"""Hide real text in pictures and check whether the search for readable data finds it.

Every picture is also searched unchanged. A find counts only when it is reported as text and starts
with the hidden bytes. Which text goes where follows from the SHA-256 of the file and the picture.
"""

from __future__ import annotations

import base64
import gzip
import json
import time
import zlib
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache, lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.layouts import search
from stegomine.analysis.statistics import measure
from stegomine.core.image import LoadedImage
from stegomine.core.png import PngStructure
from stegomine.stego.raw import Layout, RawReader

from . import catalog
from .cases import load, random
from .metrics import Rate, f1, precision
from .run import VIEWS, View, origin

LENGTHS = (12, 24, 40, 80, 200, 1000)
ANALYZED = (40, 200, 1000, 5000)
"""Lengths for which a part of the pictures also goes through the statistical tests."""
KINDS = (
    "prose",
    "short messages",
    "Python",
    "JavaScript",
    "C",
    "Go",
    "HTML",
    "JSON files",
    "JSON messages",
    "YAML",
    "CSV",
    "XML",
    "UTF-8",
    "Base64",
    "hexadecimal",
    "compressed bytes",
    "random bytes",
)
"""JSON messages are complete objects without spaces, made of real names and values. Compressed
bytes are raw Deflate data without a header. Random bytes stand for encrypted data."""
UNREADABLE = ("compressed bytes", "random bytes")
STANDARD = "RGB, plane 0"


@dataclass(frozen=True)
class Pattern:
    """How a text is written: the layout, and what stands in front of it."""

    layout: Layout
    front: str = ""


PATTERNS = {
    STANDARD: Pattern(Layout()),
    "lowest bit first": Pattern(Layout(first_bit="lowest")),
    "BGR": Pattern(Layout(channels="BGR")),
    "red only": Pattern(Layout(channels="R")),
    "columns": Pattern(Layout(order="columns")),
    "plane 1": Pattern(Layout(planes=(1,))),
    "plane 2": Pattern(Layout(planes=(2,))),
    "plane 3": Pattern(Layout(planes=(3,))),
    "plane 5": Pattern(Layout(planes=(5,))),
    "planes 1 and 0": Pattern(Layout(planes=(1, 0))),
    "size in 4 bytes": Pattern(Layout(), "size"),
    "random position": Pattern(Layout(), "random"),
    "scattered": Pattern(Layout(), "scattered"),
}
PATTERN_KINDS = ("prose", "Python", "JSON files", "JSON messages")
PATTERN_LENGTHS = (24, 40, 200)


@dataclass(frozen=True)
class TextCase:
    kind: str
    length: int
    """In characters."""
    pattern: str = STANDARD


CASES = [
    *(TextCase(kind, length) for kind in KINDS for length in LENGTHS),
    *(
        TextCase(kind, length, pattern)
        for pattern in PATTERNS
        for kind in PATTERN_KINDS
        for length in PATTERN_LENGTHS
        if pattern != STANDARD
    ),
]
ANALYSIS_CASES = [
    TextCase(kind, length)
    for kind in KINDS
    for length in ANALYZED
    # Few documents have enough short values for a longer message.
    if kind != "JSON messages" or length <= 1000
]


def _json_values(value: Any) -> Iterator[tuple[str, Any]]:
    """Names with short values, from everywhere in a document."""
    if isinstance(value, dict):
        for name, inner in value.items():
            if len(json.dumps(inner)) <= 40:
                yield name, inner
            else:
                yield from _json_values(inner)
    elif isinstance(value, list):
        for inner in value[:50]:
            yield from _json_values(inner)


@lru_cache(256)
def _json_pairs(content: str) -> list[str]:
    pairs = [
        json.dumps({name: value}, separators=(",", ":"))[1:-1]
        for name, value in dict(_json_values(json.loads(content))).items()
        if len(name) <= 30
    ]
    # Escaped characters would make a message of digits and backslashes.
    return [pair for pair in pairs if "\\u" not in pair]


def _json_message(content: str, length: int, chance: np.random.Generator) -> bytes | None:
    """A complete object that is at most `length` bytes long and fills most of them."""
    pairs = _json_pairs(content)
    for _ in range(20):
        chosen: list[str] = []
        size = 1
        for index in chance.permutation(len(pairs)):
            if size + len(pairs[index]) + 1 <= length:
                chosen.append(pairs[index])
                size += len(pairs[index]) + 1
        if size >= length * 0.7:
            return f"{{{','.join(chosen)}}}".encode()
    return None


@cache
def _files(folder: Path, chosen: str) -> dict[str, list[tuple[str, str]]]:
    """SHA-256 and content of every text, by kind, in the fixed order of the list."""
    files: dict[str, list[tuple[str, str]]] = {}
    for item in catalog.catalog("texts")[1]:
        if item.set == chosen:
            content = catalog.read(folder, item, "texts")
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = content.decode("latin-1")
            files.setdefault(item.group, []).append((item.sha256, text))
    return files


def excerpt(folder: Path, chosen: str, kind: str, length: int, number: int) -> bytes:
    """The bytes of one sample. The same number gives the same place at every length."""
    chance = np.random.default_rng([number, *f"{chosen} {kind}".encode()])
    if kind == "random bytes":
        return chance.bytes(length)
    if kind == "hexadecimal":
        return chance.bytes(length // 2).hex().encode()
    if kind == "Base64":
        return base64.b64encode(chance.bytes(length))[:length]
    source = {"JSON files": "JSON", "JSON messages": "JSON", "compressed bytes": "prose"}
    files = _files(folder, chosen)[source.get(kind, kind)]
    for attempt in range(200):
        _, text = files[(number + attempt) % len(files)]
        if kind == "JSON messages":
            message = _json_message(text, length, chance)
            if message is not None:
                return message
            continue
        if kind == "compressed bytes":
            return zlib.compress(text.encode()[: length * 12], wbits=-15)[:length]
        # A quarter of the samples start where the file does, and half of those of JSON files.
        start = 0
        if chance.random() > (0.5 if kind == "JSON files" else 0.25) or kind == "short messages":
            start = text.find("\n", int(chance.integers(len(text)))) + 1
        part = text[start:].lstrip()[:length]
        # Only UTF-8 samples hold other characters, and then in most of their words.
        plain = part.isascii() and all(c.isprintable() or c in "\t\r\n" for c in part)
        if len(part) == length and (
            sum(not c.isascii() for c in part) if kind == "UTF-8" else plain
        ):
            return part.encode()
    raise ValueError(f"no text of the kind {kind} is long enough for {length} characters")


def write(rgb: np.ndarray, data: bytes, layout: Layout) -> None:
    """Replace the first bits of a layout. Written apart from the reader, to check both."""
    view = rgb if layout.order == "rows" else rgb.transpose(1, 0, 2)
    order = "big" if layout.first_bit == "highest" else "little"
    bits = np.unpackbits(np.frombuffer(data, np.uint8), bitorder=order)
    channels, planes = len(layout.channels), len(layout.planes)
    index = np.arange(len(bits))
    sample = index // planes
    first, second = np.divmod(sample // channels, view.shape[1])
    channel = np.array(["RGB".index(name) for name in layout.channels])[sample % channels]
    for number, plane in enumerate(layout.planes):
        mine = index % planes == number
        place = first[mine], second[mine], channel[mine]
        view[place] = view[place] & ~np.uint8(1 << plane) | bits[mine] << plane


def embed(rgb: np.ndarray, data: bytes, pattern: Pattern, chance: np.random.Generator) -> None:
    if pattern.front == "scattered":
        places = chance.choice(rgb.size, len(data) * 8, replace=False)
        flat = rgb.reshape(-1)
        flat[places] = flat[places] & 254 | np.unpackbits(np.frombuffer(data, np.uint8))
        return
    if pattern.front == "size":
        data = len(data).to_bytes(4, "big") + data
    elif pattern.front == "random":
        # Any bit, not only the start of a byte. What stands in front stays as it is.
        size = rgb.size // 8
        before = int(chance.integers(1, size * 8 - len(data) * 8))
        flat = rgb.reshape(-1)
        bits = np.unpackbits(np.frombuffer(data, np.uint8))
        flat[before : before + len(bits)] = flat[before : before + len(bits)] & 254 | bits
        return
    write(rgb, data, pattern.layout)


def as_image(rgb: np.ndarray) -> LoadedImage:
    height, width = rgb.shape[:2]
    return LoadedImage(b"", rgb, None, PngStructure(width, height, 8, 2, False, (), 0), "")


def _texts(rgb: np.ndarray) -> tuple[list[str], list[bytes], float]:
    """Kind and first bytes of everything the search reports, and its time."""
    image = as_image(rgb)
    started = time.perf_counter()
    hits = search(image)
    seconds = time.perf_counter() - started
    starts = [RawReader(image, hit.layout).read(hit.offset, 64) for hit in hits]
    return [hit.content.kind for hit in hits], starts, seconds


def _found(kinds: list[str], starts: list[bytes], data: bytes) -> bool:
    size = min(len(data), 64)
    return any(
        kind == "text" and start[:size] == data[:size]
        for kind, start in zip(kinds, starts, strict=True)
    )


Job = tuple[Path, str, catalog.Item, View, list[tuple[int, int]], list[tuple[int, int]]]


def _examine(job: Job) -> list[dict[str, Any]]:
    folder, chosen, item, view, texts, analyzed = job
    rgb = load(
        catalog.read(folder, item),
        pixels=view.pixels,
        reduce=view.reduce,
        change=view.change,
        sha256=item.sha256,
    )
    common = {"image": item.sha256, "group": view.name}
    kinds, _, seconds = _texts(rgb)
    rows = [
        {
            **common,
            "case": None,
            "text": "text" in kinds,
            "other": len(kinds) - kinds.count("text"),
            "seconds": seconds,
        }
    ]
    for cases, numbers, full in ((CASES, texts, False), (ANALYSIS_CASES, analyzed, True)):
        for index, number in numbers:
            case = cases[index]
            data = excerpt(folder, chosen, case.kind, case.length, number)
            if len(data) * 8 + 64 > rgb.shape[0] * rgb.shape[1] * (
                1 if case.pattern == "red only" else 3
            ):
                continue
            changed = rgb.copy()
            chance = random(item.sha256, f"{case.kind} {case.length} {case.pattern}")
            embed(changed, data, PATTERNS[case.pattern], chance)
            kinds, starts, _ = _texts(changed)
            row = {
                **common,
                "case": [case.kind, case.length, case.pattern],
                "text": _found(kinds, starts, data),
                "any": bool(kinds),
            }
            if full:
                found = statistical_findings(measure(changed), check_colors(changed))
                row["levels"] = {finding.id: finding.level for finding in found}
            rows.append(row)
    return rows


def jobs(folder: Path, chosen: str, per_case: int, per_analysis: int) -> list[Job]:
    """Each case uses `per_case` pictures, taken in turn from all groups."""
    items = [item for item in catalog.catalog()[1] if item.set == chosen]
    plan: dict[tuple[View, catalog.Item], tuple[list, list]] = {}
    groups = []
    for view in VIEWS:
        if view.per_case or view.group == "icons":
            members = [(view, item) for item in items if item.group == view.group]
            plan.update((member, ([], [])) for member in members)
            if members and view.per_case:
                groups.append(members)
    for column, cases, count in ((0, CASES, per_case), (1, ANALYSIS_CASES, per_analysis)):
        used = [0] * len(groups)
        for index in range(len(cases)):
            for number in range(count):
                group = number % len(groups)
                member = groups[group][used[group] % len(groups[group])]
                used[group] += 1
                plan[member][column].append((index, number))
    return [(folder, chosen, item, view, *numbers) for (view, item), numbers in plan.items()]


def run(
    folder: Path, chosen: str, per_case: int, per_analysis: int, output: Path, workers: int | None
) -> None:
    todo = jobs(folder, chosen, per_case, per_analysis)
    started = time.monotonic()
    with gzip.open(output, "wt", encoding="utf-8") as file:
        header = {"set": chosen, "per_case": per_case, "per_analysis": per_analysis, **origin()}
        file.write(json.dumps(header) + "\n")
        with ProcessPoolExecutor(workers) as pool:
            for done, rows in enumerate(pool.map(_examine, todo, chunksize=4), 1):
                file.writelines(json.dumps(row) + "\n" for row in rows)
                if done % 1000 == 0:
                    minutes = (time.monotonic() - started) / 60
                    print(f"{done} of {len(todo)} images, {minutes:.1f} minutes", flush=True)


def _rate(rows: list[dict[str, Any]], key: str = "text") -> Rate:
    return Rate(sum(row[key] for row in rows), len(rows))


def _cell(rows: list[dict[str, Any]]) -> str:
    return f"{_rate(rows).value:.0%}" if rows else "none"


def render(header: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    clean = [row for row in rows if row["case"] is None]
    hidden = [row for row in rows if row["case"] is not None and "levels" not in row]
    analyzed = [row for row in rows if "levels" in row]
    groups = list(dict.fromkeys(row["group"] for row in clean))
    readable = [row for row in hidden if row["case"][0] not in UNREADABLE]
    standard = [row for row in hidden if row["case"][2] == STANDARD]
    lines = [
        f"STEGOMINE {header['version']}, commit {header['commit']}, {header['set']} set. "
        f"{len(clean):,} unchanged pictures and {len(hidden) + len(analyzed):,} with hidden data.",
        "",
        "## Unchanged pictures in which text is reported",
        "",
        "| Group | False positives | Other finds |",
        "| --- | --- | --- |",
    ]
    for group in groups:
        members = [row for row in clean if row["group"] == group]
        lines.append(f"| {group} | {_rate(members)} | {sum(row['other'] for row in members)} |")
    lines += [f"| all | {_rate(clean)} | {sum(row['other'] for row in clean)} |", ""]

    lines += [f"## Found by kind and length ({STANDARD}, from the first pixel)", ""]
    lines += ["| Text | " + " | ".join(f"{length:,}" for length in LENGTHS) + " |"]
    lines += ["|" + " --- |" * (len(LENGTHS) + 1)]
    for kind in KINDS:
        cells = [
            _cell([row for row in standard if row["case"][:2] == [kind, length]])
            for length in LENGTHS
        ]
        lines.append(f"| {kind} | " + " | ".join(cells) + " |")

    lines += ["", "## Found by pattern", ""]
    head = [f"{kind}, {length}" for kind in PATTERN_KINDS for length in PATTERN_LENGTHS]
    lines += ["| Pattern | " + " | ".join(head) + " |", "|" + " --- |" * (len(head) + 1)]
    for pattern in PATTERNS:
        cells = [
            _cell([row for row in hidden if row["case"] == [kind, length, pattern]])
            for kind in PATTERN_KINDS
            for length in PATTERN_LENGTHS
        ]
        lines.append(f"| {pattern} | " + " | ".join(cells) + " |")

    lines += ["", "## Precision, recall and F1", ""]
    lines += [
        "Readable kinds from the first pixel, all lengths equally. Precision for pictures of",
        "",
    ]
    lines[-2] += " which half, or 1 of 100, hold text."
    lines += [
        "| Pictures or text | Recall | False negatives | False positives | Precision, half |"
        " F1, half | Precision, 1% | F1, 1% |",
        "|" + " --- |" * 8,
    ]
    basis = [row for row in readable if row["case"][2] == STANDARD]
    everything = _rate(clean)
    for name, found, wrong in (
        *(
            (
                group,
                [row for row in basis if row["group"] == group],
                _rate([row for row in clean if row["group"] == group]),
            )
            for group in groups
        ),
        *(
            (kind, [row for row in basis if row["case"][0] == kind], everything)
            for kind in KINDS
            if kind not in UNREADABLE
        ),
        ("all", basis, everything),
    ):
        if not found:
            continue
        recall = _rate(found)
        cells = [str(recall), f"{1 - recall.value:.1%}", str(wrong)]
        for common in (0.5, 0.01):
            right = precision(recall.value, wrong.value, common)
            cells += [
                "none" if value is None else f"{value:.1%}"
                for value in (right, f1(right, recall.value))
            ]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")

    if analyzed:
        lines += ["", "## The same texts in the statistical tests", ""]
        lines += ["Text search / any statistical anomaly / one of both.", ""]
        lines += ["| Text | " + " | ".join(f"{length:,}" for length in ANALYZED) + " |"]
        lines += ["|" + " --- |" * (len(ANALYZED) + 1)]
        for kind in KINDS:
            cells = []
            for length in ANALYZED:
                part = [row for row in analyzed if row["case"][:2] == [kind, length]]
                alarms = ["anomaly" in row["levels"].values() for row in part]
                both = [alarm or row["text"] for alarm, row in zip(alarms, part, strict=True)]
                cells.append(
                    f"{_cell(part)} / {sum(alarms) / len(part):.0%} / {sum(both) / len(part):.0%}"
                    if part
                    else "none"
                )
            lines.append(f"| {kind} | " + " | ".join(cells) + " |")
    seconds = sorted(row["seconds"] for row in clean)
    lines += [
        "",
        f"Time of one search: middle {seconds[len(seconds) // 2] * 1000:.1f} ms, "
        f"95% are below {seconds[int(len(seconds) * 0.95)] * 1000:.1f} ms.",
        "",
    ]
    return "\n".join(lines)


def compare(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> str:
    """What the second version finds or loses against the first, on the same cases."""
    # Rows of the statistical tests can be missing in one of the two.
    old, new = ([row for row in rows if "levels" not in row] for rows in (old, new))
    names = [
        [(row["image"], row["group"], str(row["case"])) for row in rows] for rows in (old, new)
    ]
    if names[0] != names[1]:
        raise ValueError("the two results do not hold the same cases")
    gained, lost, wrong = Counter(), Counter(), Counter()
    for first, second in zip(old, new, strict=True):
        if first["case"] is None:
            wrong[first["text"], second["text"]] += 1
        elif first["text"] != second["text"]:
            (gained if second["text"] else lost)[first["case"][0]] += 1
    lines = [
        f"False positives: {wrong[False, True]} new, {wrong[True, False]} gone, "
        f"{wrong[True, True]} in both.",
        "",
        "| Text | Newly found | Lost |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {kind} | {gained[kind]:,} | {lost[kind]:,} |" for kind in KINDS]
    lines.append(f"| all | {gained.total():,} | {lost.total():,} |")
    return "\n".join(lines)
