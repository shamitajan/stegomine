"""Read an exported experiment and compare a repetition with it. The file is untrusted."""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from .. import config
from ..analysis.evidence import Level
from ..core.filenames import safe_filename
from ..errors import StegomineError
from ..stego.engine import EmbedSettings
from .export import FORMAT, VERSIONS, AnyExperiment, ExportedExperiment

# Other processors and library versions may round the last digits differently.
TOLERANCE = 1e-9
WIDER_TOLERANCE = 1e-6


class _Envelope(BaseModel):
    format: Any = None
    format_version: Any = None


@dataclass(frozen=True)
class Difference:
    trial: int | None
    figure: str
    expected: str
    found: str


@dataclass(frozen=True)
class RuleChange:
    """A result that differs because a test changed after the file was made."""

    trial: int | None
    finding: str
    title: str
    recorded: Level
    recalculated: Level
    places_differ: bool
    """Whether the planes, channels or rows differ, which can happen at the same level."""


def _invalid(message: str = "This is not a complete STEGOMINE experiment file.") -> StegomineError:
    return StegomineError("invalid_recipe", message, 422)


def parse(content: bytes) -> AnyExperiment:
    if len(content) > config.MAX_RECIPE_BYTES:
        raise StegomineError(
            "recipe_too_large",
            "The experiment file is too large.",
            413,
            limit_bytes=config.MAX_RECIPE_BYTES,
        )
    try:
        envelope = _Envelope.model_validate_json(content)
        if envelope.format != FORMAT:
            raise _invalid("This file is not an exported STEGOMINE experiment.")
        version = envelope.format_version
        # In Python, true equals 1.
        if type(version) is not int or version not in VERSIONS:
            raise _invalid("This experiment was exported by a different version of STEGOMINE.")
        data = VERSIONS[version].model_validate_json(content)
    except ValidationError:
        # The details would repeat parts of the file, which may be private.
        raise _invalid() from None
    _check(data)
    image = data.image.model_copy(update={"filename": safe_filename(data.image.filename)})
    return data.model_copy(update={"image": image})


def _check(data: AnyExperiment) -> None:
    """Rules between fields, which a type cannot express."""
    if (data.payload.kind == "test_data") != (data.payload.seed is not None):
        raise _invalid()
    for number, trial in enumerate(data.trials, 1):
        chosen = trial.settings
        scattered = chosen.placement == "scattered"
        try:
            settings = EmbedSettings(
                chosen.channels, scattered=scattered, planes=tuple(chosen.planes)
            )
        except StegomineError:
            raise _invalid() from None
        if (
            trial.number != number
            or list(settings.planes) != chosen.planes
            or settings.bits != chosen.bits
            or scattered != (trial.seed is not None)
            or set(trial.quality.channels) != set("RGB")
            or set(trial.quality.changed_bits) != set("RGB")
        ):
            raise _invalid()


def _same(first: Any, second: Any, tolerance: float) -> bool:
    if isinstance(first, dict):
        return first.keys() == second.keys() and all(
            _same(first[key], second[key], tolerance) for key in first
        )
    if isinstance(first, list):
        return len(first) == len(second) and all(
            _same(a, b, tolerance) for a, b in zip(first, second, strict=True)
        )
    if isinstance(first, float) and isinstance(second, float):
        return math.isclose(first, second, rel_tol=tolerance, abs_tol=tolerance)
    return first == second


def _text(value: Any) -> str:
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return f"{value:,}" if isinstance(value, int) else f"{value:.9g}"


def _scalars(expected: dict, found: dict, names: dict[str, tuple[str, float]]) -> Iterator[tuple]:
    for key, (name, tolerance) in names.items():
        if not _same(expected[key], found[key], tolerance):
            yield name, _text(expected[key]), _text(found[key])


def _statistics(expected: dict, found: dict) -> Iterator[tuple]:
    """Compare the measurements of an image. Groups are named once, without every value.

    A file from an older version is compared by the figures and the rules it holds.
    """
    groups = {
        "Histograms": ("histogram", "minimum", "maximum", "distinct_values"),
        "Entropy, mean and bit statistics": ("mean", "deviation", "entropy", "planes"),
        "Chi-square values": ("chi_square",),
        "Sample pair estimates": ("sample_pair_estimate", "plane_pair_estimates"),
        "Replaced bits": ("weighted",),
    }
    for name, keys in groups.items():
        tolerance = WIDER_TOLERANCE if name == "Chi-square values" else TOLERANCE
        if not all(
            _same(a[key], b[key], tolerance)
            for a, b in zip(expected["channels"], found["channels"], strict=True)
            for key in keys
            if key in a
        ):
            yield name, "", ""
    # A changed rule can change the level of the same figures. That is listed by `rule_changes`.
    if any(same_rule for _, _, same_rule, _ in _other_results(expected, found)):
        yield "Test results", "", ""


def _rule(finding: dict) -> tuple:
    # Files before version 4 do not hold the number, and their tests had their first results.
    return finding["rule"], finding.get("rule_version", 1)


def _other_results(expected: dict, found: dict) -> Iterator[tuple[dict, dict, bool, bool]]:
    """Findings with another level or other places than in the file, whether the rules are the same,
    and whether the places differ. The first file version holds no places."""
    now = {item["id"]: item for item in found["findings"]}
    for item in expected["findings"]:
        match = now.get(item["id"])
        if match is None:
            continue
        moved = "places" in item and not _same(item["places"], match["places"], TOLERANCE)
        if moved or match["level"] != item["level"]:
            yield item, match, _rule(item) == _rule(match), moved


def _trial(expected: dict, found: dict) -> Iterator[tuple]:
    # Times depend on the computer and are never compared.
    if None not in (expected["pixels_sha256"], found["pixels_sha256"]):
        if expected["pixels_sha256"] != found["pixels_sha256"]:
            yield "Pixels of the result", "", ""
    yield from _scalars(
        expected, found, {"recovered": ("Recovered", 0), "capacity_bytes": ("Capacity", 0)}
    )
    first, second = expected["quality"], found["quality"]
    yield from _scalars(
        first,
        second,
        {
            "mse": ("MSE", 0),
            "psnr": ("PSNR", TOLERANCE),
            "ssim": ("SSIM", WIDER_TOLERANCE),
            "changed_pixels": ("Changed pixels", 0),
            "changed_samples": ("Changed values", 0),
            "total_pixels": ("Pixels", 0),
            "max_difference": ("Largest difference", 0),
        },
    )
    for name, key in (
        ("Changed area", "changed_region"),
        ("Changes by bit", "changed_bits"),
        ("Quality by channel", "channels"),
    ):
        if not _same(first[key], second[key], WIDER_TOLERANCE if key == "channels" else 0):
            yield name, "", ""
    yield from _statistics(expected, found)


def _key(trial: dict) -> tuple:
    return (*(str(value) for value in trial["settings"].values()), trial["seed"])


def rule_changes(saved: AnyExperiment, repeated: ExportedExperiment) -> list[RuleChange]:
    """Results that differ from the file because the rules of a test have changed since."""
    old, new = saved.model_dump(), repeated.model_dump()
    done = {_key(trial): trial for trial in new["trials"]}
    pairs = [(None, old["original"], new["original"])]
    pairs += [(trial["number"], trial, done.get(_key(trial))) for trial in old["trials"]]
    return [
        RuleChange(number, item["id"], match["title"], item["level"], match["level"], moved)
        for number, expected, found in pairs
        if found
        for item, match, same_rule, moved in _other_results(expected, found)
        if not same_rule
    ]


def differences(saved: AnyExperiment, repeated: ExportedExperiment) -> list[Difference]:
    """Every figure that is not the same. `repeated` must include its fingerprints."""
    old, new = saved.model_dump(), repeated.model_dump()
    result = []
    # The same pixels in another PNG file are the same image for an experiment.
    if old["image"]["pixels_sha256"] != new["image"]["pixels_sha256"]:
        result.append(Difference(None, "Image", "", ""))
    first, second = old["payload"], new["payload"]
    if any(first[key] != second[key] for key in ("kind", "size_bytes", "seed")) or first[
        "sha256"
    ] not in (None, second["sha256"]):
        result.append(Difference(None, "Payload", "", ""))
    result += [Difference(None, *item) for item in _statistics(old["original"], new["original"])]

    done = {_key(trial): trial for trial in new["trials"]}
    for trial in old["trials"]:
        match = done.get(_key(trial))
        if match is None:
            result.append(Difference(trial["number"], "Not repeated", "", ""))
        else:
            result += [Difference(trial["number"], *item) for item in _trial(trial, match)]
    return result
