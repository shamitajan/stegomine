"""Check that the sets are complete and have nothing in common."""

from __future__ import annotations

import hashlib
import io
import json
from collections import Counter, defaultdict
from collections.abc import Collection
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
from PIL import Image

from . import catalog

LINE = 25
"""Shorter lines of a text, such as a bracket, say nothing about its origin."""
_ONES = np.array([value.bit_count() for value in range(256)], np.uint8)


def mark(picture: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """64 bits that say where a small copy gets brighter to the right, and its 8 by 8 colors."""
    gray = np.asarray(picture.convert("L").resize((9, 8), Image.Resampling.BOX), int)
    colors = np.asarray(picture.convert("RGB").resize((8, 8), Image.Resampling.BOX), np.int16)
    return np.packbits(gray[:, 1:] > gray[:, :-1]), colors.reshape(-1)


def alike(
    bits: np.ndarray, colors: np.ndarray, others: np.ndarray, paints: np.ndarray, strict: np.ndarray
) -> np.ndarray:
    """Which of the other pictures look like this one. Small icons need a closer match."""
    distance = _ONES[others ^ bits].sum(1)
    near = np.flatnonzero(distance <= 10)
    color = np.abs(paints[near] - colors).mean(1)
    far = distance[near]
    close = (far <= 3) & (color <= 5)
    loose = (color <= 14) | ((far <= 4) & (color <= 40))
    return near[np.where(strict[near], close, loose)]


def _mark(folder: Path, sha256: str) -> tuple[str, np.ndarray, np.ndarray] | None:
    path = folder / "images" / sha256
    if not path.exists():
        return None
    content = path.read_bytes()
    intact = hashlib.sha256(content).hexdigest() == sha256
    with Image.open(io.BytesIO(content)) as picture:
        return ("intact" if intact else "changed", *mark(picture))


def _look_alikes(items: list[catalog.Item], marks: list, chosen: Collection[str]) -> Counter:
    """Pairs of pictures from two sets, one of them in `chosen`, that look alike."""
    bits = np.stack([entry[1] for entry in marks])
    colors = np.stack([entry[2] for entry in marks])
    icons = np.array([item.group == "icons" for item in items])
    names = np.array([item.set for item in items])
    pairs: Counter = Counter()
    for index in np.flatnonzero(np.isin(names, list(chosen))):
        for other in alike(bits[index], colors[index], bits, colors, icons | icons[index]):
            if names[other] != names[index] and (names[other] not in chosen or other > index):
                pairs[tuple(sorted((names[index], names[other])))] += 1
    return pairs


def _shared_lines(folder: Path, chosen: Collection[str]) -> tuple[int, int, list[str]]:
    """Files read, files with a wrong SHA-256, and files that share over 2% of their lines."""
    lines: dict[str, set[str]] = defaultdict(set)
    files = []
    wrong = 0
    for item in catalog.catalog("texts")[1]:
        path = folder / "texts" / item.sha256
        if not path.exists():
            continue
        content = path.read_bytes()
        wrong += hashlib.sha256(content).hexdigest() != item.sha256
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        mine = [line.strip() for line in text.splitlines() if len(line.strip()) >= LINE][:3000]
        lines[item.set].update(mine)
        files.append((item, mine))
    bad = []
    for item, mine in files:
        if item.set in chosen and mine:
            others = [known for name, known in lines.items() if name != item.set]
            if sum(any(line in known for known in others) for line in mine) > len(mine) * 0.02:
                bad.append(f"{item.set} {item.group} {item.member}")
    return len(files), wrong, bad


def audit(folder: Path, chosen: Collection[str], workers: int | None = None) -> str:
    """Pictures and texts that are missing in `folder` are counted and left out."""
    lines = ["| List | SHA-256 |", "| --- | --- |"]
    for path in (catalog.LIST, catalog.TEXTS):
        lines.append(f"| {path.name} | {hashlib.sha256(path.read_bytes()).hexdigest()} |")
    for kind in ("images", "texts"):
        sources, items = catalog.catalog(kind)
        sets = [name for name in catalog.SETS if any(item.set == name for item in items)]
        counts = Counter((item.set, item.group) for item in items)
        lines += ["", f"## {kind}", "", "| Group | " + " | ".join(sets) + " |"]
        lines.append("|" + " --- |" * (len(sets) + 1))
        for group in dict.fromkeys(item.group for item in items):
            cells = " | ".join(f"{counts[name, group]:,}" for name in sets)
            lines.append(f"| {group} | {cells} |")
        cells = " | ".join(f"{sum(item.set == name for item in items):,}" for name in sets)
        lines += [f"| all | {cells} |", ""]
        repeated = len(items) - len({item.sha256 for item in items})
        lines.append(f"Files listed twice: {repeated}.")
        for name in chosen:
            # The order of a list does not change this figure.
            listed = sorted(item.sha256 for item in items if item.set == name)
            digest = hashlib.sha256("\n".join(listed).encode()).hexdigest()
            lines.append(f"{name}: {len(listed):,} files, SHA-256 over all their hashes {digest}.")
        used = defaultdict(set)
        for item in items:
            used[item.source].add(item.set)
        for index, names in used.items():
            if len(names) > 1 and names & set(chosen):
                lines.append(
                    f"Source in several sets: {json.dumps(sources[index].url)} in "
                    f"{', '.join(sorted(names))}."
                )
    items = catalog.catalog()[1]
    with ProcessPoolExecutor(workers) as pool:
        found = list(pool.map(partial(_mark, folder), [i.sha256 for i in items], chunksize=32))
    there = [(item, entry) for item, entry in zip(items, found, strict=True) if entry]
    changed = sum(entry[0] == "changed" for _, entry in there)
    lines += ["", "## Contents", ""]
    lines.append(
        f"{len(there):,} of {len(items):,} pictures were read, {changed} do not match their hash."
    )
    pairs = _look_alikes([item for item, _ in there], [entry for _, entry in there], chosen)
    lines.append(f"Pairs of pictures in different sets that look alike: {sum(pairs.values())}.")
    lines += [f"- {first} and {second}: {count}" for (first, second), count in pairs.items()]
    read, wrong, bad = _shared_lines(folder, chosen)
    lines.append(f"{read:,} texts were read, {wrong} do not match their hash.")
    lines.append(f"Texts that share more than 2% of their lines with another set: {len(bad)}.")
    lines += [f"- {name}" for name in bad]
    return "\n".join(lines)
