"""The benchmark images and texts: where they come from, and which set each one belongs to.

`images.json` and `texts.json` list every file with its SHA-256. Only listed files are read from an
archive, only into memory, and they are saved under their SHA-256, so no path in an archive is ever
used.

A source whose address ends with "/" is a folder of single files. Each of its images is a download
of its own.
"""

from __future__ import annotations

import hashlib
import http.client
import io
import json
import shutil
import subprocess
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable, Collection, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import IO, Literal

LIST = Path(__file__).with_name("images.json")
TEXTS = Path(__file__).with_name("texts.json")
SETS = (
    "tuning",
    "validation",
    "test",
    "validation-2",
    "test-2",
    "validation-3",
    "test-3",
    "validation-4",
    "test-4",
    "tuning-4",
    "validation-5",
    "validation-6",
)
"""The first three sets served up to version 1.3.0, the next two for 1.4.0, then two for 1.5.0 and
two for 1.6.0. A set named `test` gives one final result. After that it only serves for development.
`tuning-4` holds kinds of pictures that the older development sets lack. `validation-5` only holds
textures, which no set for validation had. `validation-6` measures the checks against the picture.
It was collected after their rules were fixed.
All versions of one picture stay in one set, and so do all texts from one project."""
TEXT_SETS = ("tuning", "validation-3", "test-3", "validation-4", "test-4")
GROUPS = {
    "small": "small photographs from JPEG files",
    "large": "large photographs from JPEG files",
    "lossless": "photographs from PNG and TIFF files",
    "artwork": "wallpapers that are drawn or rendered",
    "clip art": "flat drawings with few colors",
    "screenshots": "screenshots and figures of a manual",
    "icons": "small PNG files: icons, symbols and parts of games",
    "pixel art": "pixel art and sprites of games",
    "palette": "PNG files that store a color table",
    "textures": "textures and patterns that are made to repeat",
}
MAX_FILE_BYTES = 100_000_000
# Ubuntu removes replaced packages from its archive. Launchpad keeps them.
LAUNCHPAD = "https://launchpad.net/ubuntu/+archive/primary/+files/"
# The archive of Ubuntu refuses the name that Python's downloader gives itself.
HEADERS = {"User-Agent": "benchmark-download/1.0"}


@dataclass(frozen=True)
class Source:
    url: str
    sha256: str | None
    size: int | None

    @property
    def single_files(self) -> bool:
        return self.url.endswith("/")


@dataclass(frozen=True)
class Item:
    set: str
    group: str
    """One of `GROUPS`, or the kind of a text."""
    source: int
    member: str
    sha256: str


def catalog(kind: Literal["images", "texts"] = "images") -> tuple[list[Source], list[Item]]:
    data = json.loads((LIST if kind == "images" else TEXTS).read_text("utf-8"))
    sources = [
        Source(item["url"], item.get("sha256"), item.get("bytes")) for item in data["sources"]
    ]
    return sources, [Item(*row) for row in data[kind]]


def _open(url: str) -> IO[bytes]:
    if not url.startswith("https://"):
        raise ValueError("only HTTPS addresses are allowed")
    return urllib.request.urlopen(  # noqa: S310
        urllib.request.Request(url, headers=HEADERS),  # noqa: S310
        timeout=60,
    )


def _patiently(action: Callable[[], None]) -> None:
    """A lost connection is common among thousands of downloads. A refusal is not tried again."""
    for wait in (1, 5, None):
        try:
            return action()
        except urllib.error.HTTPError as error:
            if error.code < 500 or wait is None:
                raise
        except (OSError, http.client.HTTPException):
            if wait is None:
                raise
        time.sleep(wait)


def _download(url: str, source: Source, target: Path) -> None:
    part = target.with_suffix(".part")
    digest, size = hashlib.sha256(), 0
    with _open(url) as reply, part.open("wb") as file:
        while block := reply.read(1 << 20):
            size += len(block)
            if size > source.size:
                raise ValueError("the download is larger than listed")
            digest.update(block)
            file.write(block)
    if digest.hexdigest() != source.sha256:
        part.unlink()
        raise ValueError("the download does not match its SHA-256")
    part.replace(target)


def _download_single(source: Source, item: Item, images: Path) -> None:
    url = source.url + urllib.parse.quote(item.member)
    with _open(url) as reply:
        content = reply.read(MAX_FILE_BYTES + 1)
    _save(item.member, content, item.sha256, images)


def _save(member: str, content: bytes, expected: str, images: Path) -> None:
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"{member} does not match its SHA-256")
    part = images / f"{expected}.part"
    part.write_bytes(content)
    part.replace(images / expected)


def _package_data(path: Path) -> io.BytesIO:
    """The compressed tar file inside a Debian package, which is an `ar` archive."""
    with path.open("rb") as file:
        if file.read(8) != b"!<arch>\n":
            raise ValueError("not a Debian package")
        while header := file.read(60):
            name, size = header[:16].strip(), int(header[48:58])
            if name.startswith(b"data.tar"):
                content = file.read(size)
                break
            file.seek(size + size % 2, io.SEEK_CUR)
        else:
            raise ValueError("the package holds no data")
    if name.rstrip(b"/").endswith(b".zst"):
        try:
            from compression import zstd  # Python 3.14 or later
        except ImportError:
            tool = shutil.which("dpkg-deb")
            if tool is None:
                raise RuntimeError("Python 3.14 or dpkg-deb is needed to open packages") from None
            command = [tool, "--fsys-tarfile", str(path)]
            content = subprocess.run(command, check=True, capture_output=True).stdout  # noqa: S603
        else:
            content = zstd.decompress(content)
    return io.BytesIO(content)


def _members(path: Path) -> Iterator[tuple[str, bytes]]:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if not member.is_dir() and member.file_size <= MAX_FILE_BYTES:
                    yield member.filename, archive.read(member)
        return
    if path.suffix == ".deb":
        archive = tarfile.open(fileobj=_package_data(path), mode="r:*")
    else:
        archive = tarfile.open(path, mode="r:*")
    with archive:
        for member in archive:
            if member.isfile() and member.size <= MAX_FILE_BYTES:
                yield member.name.removeprefix("./"), archive.extractfile(member).read()


def fetch(folder: Path, sets: Collection[str] = SETS) -> None:
    """Download what is missing of these sets. Safe to run again after an interruption."""
    for kind in ("images", "texts"):
        _fetch(folder, kind, sets)


def _fetch(folder: Path, kind: Literal["images", "texts"], sets: Collection[str]) -> None:
    sources, items = catalog(kind)
    items = [item for item in items if item.set in sets]
    files, archives = folder / kind, folder / "archives"
    files.mkdir(parents=True, exist_ok=True)
    archives.mkdir(exist_ok=True)
    for index, source in enumerate(sources):
        missing = [
            item for item in items if item.source == index and not (files / item.sha256).exists()
        ]
        if not missing:
            continue
        if source.single_files:
            print(f"{index + 1} of {len(sources)}: {len(missing):,} files", flush=True)
            with ThreadPoolExecutor(8) as pool:
                downloads = [partial(_download_single, source, item, files) for item in missing]
                list(pool.map(_patiently, downloads))
            continue
        wanted = {item.member: item.sha256 for item in missing}
        name = source.url.rsplit("/", 1)[1]
        print(f"{index + 1} of {len(sources)}: {name}", flush=True)
        path = archives / name
        if not path.exists():
            try:
                _patiently(partial(_download, source.url, source, path))
            except OSError:
                if not name.endswith(".deb"):
                    raise
                _patiently(partial(_download, LAUNCHPAD + name, source, path))
        for member, content in _members(path):
            expected = wanted.pop(member, None)
            if expected is None:
                continue
            _save(member, content, expected, files)
        if wanted:
            raise ValueError(f"{len(wanted)} listed {kind} are missing from {name}")
        path.unlink()
    print(f"{len(items):,} {kind} are ready")


def read(folder: Path, item: Item, kind: Literal["images", "texts"] = "images") -> bytes:
    content = (folder / kind / item.sha256).read_bytes()
    if hashlib.sha256(content).hexdigest() != item.sha256:
        raise ValueError(f"{item.sha256} was changed after the download")
    return content
