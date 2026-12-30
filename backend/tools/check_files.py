"""Count how often the file checks and the layout search react to ordinary PNG files.

    python -m tools.check_files FOLDER [FOLDER ...]

Folders are searched with their subfolders, and identical files are counted once. Nothing is
downloaded or changed.
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from stegomine import config
from stegomine.analysis.findings import file_structure, readable_layouts
from stegomine.analysis.layouts import search
from stegomine.analysis.metadata import inspect
from stegomine.core.image import load_png
from stegomine.errors import StegomineError


def check(path: Path) -> tuple[str, str | None, list[tuple[str, str, str]]]:
    """The file hash, why it cannot be opened, and every check that is not ordinary."""
    try:
        if path.stat().st_size > config.MAX_IMAGE_BYTES:
            return str(path), "The image file is too large.", []
        data = path.read_bytes()
    except OSError:
        return str(path), "The file cannot be read.", []
    digest = hashlib.sha256(data).hexdigest()
    try:
        image = load_png(data)
        findings = [readable_layouts(search(image)), *file_structure(inspect(image))]
    except StegomineError as error:
        return digest, error.message, []
    return digest, None, [(f.id, f.level, f.measured) for f in findings if f.level != "ordinary"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="+", type=Path)
    folders = parser.parse_args().folders
    paths = sorted({p for folder in folders for p in folder.rglob("*.png") if p.is_file()})
    seen: set[str] = set()
    refused: Counter[str] = Counter()
    levels: Counter[tuple[str, str]] = Counter()
    with ProcessPoolExecutor() as pool:
        for path, (digest, reason, found) in zip(
            paths, pool.map(check, paths, chunksize=20), strict=True
        ):
            if digest in seen:
                continue
            seen.add(digest)
            if reason:
                refused[reason] += 1
            for name, level, measured in found:
                levels[name, level] += 1
                print(f"{path}: {level}: {measured}")
    print(f"{len(seen):,} different files, {len(seen) - refused.total():,} opened")
    for reason, count in refused.most_common():
        print(f"  not opened, {count:,}: {reason}")
    for (name, level), count in sorted(levels.items()):
        print(f"  {name}, {level}: {count:,}")


if __name__ == "__main__":
    main()
