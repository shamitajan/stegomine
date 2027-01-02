"""The comparison of alarms, and the fixed rules for the pictures of `validation-6`."""

import io
import json
import os
import shutil

import numpy as np
import pytest
from PIL import Image

from tools.benchmark import alarms, catalog, collect, evaluate


def _row(case, found, image="a", **more):
    row = {"image": image, "category": "artwork", "way": None, "case": case, "alarms": found}
    return {**row, **more}


def _hidden(name):
    return next(number for number, case in enumerate(alarms.CASES) if case.name == name)


def test_every_category_has_limits_for_both_sides():
    names = {view.name for view in evaluate.CATEGORIES} | {alarms.ORDERED}
    assert set(alarms.CRITERIA) == names
    assert all(0 < criterion.lost <= 0.02 for criterion in alarms.CRITERIA.values())
    assert len(alarms.CASES) == 56
    assert {case.kind for case in alarms.CASES} == {"random", "text", "repeated"}
    assert len({(case.kind, case.name) for case in alarms.CASES}) == 56


def test_a_find_is_genuine_only_with_the_right_plane_channel_and_rows():
    row = _row(_hidden("RGB plane 0, in order, 5%"), [], rows={"R": (0, 10), "G": (0, 10)})
    right = ["data_in_order", 0, "RG", 0, 12]
    assert alarms.genuine({**row, "alarms": [right]}, []) == {
        ("data_in_order", 0, "R"),
        ("data_in_order", 0, "G"),
    }
    assert not alarms.genuine({**row, "alarms": [["data_in_order", 0, "RG", 50, 90]]}, [])
    assert not alarms.genuine({**row, "alarms": [["data_in_order", 1, "RG", 0, 12]]}, [])
    assert not alarms.genuine({**row, "alarms": [["data_in_order", 0, "B", 0, 12]]}, [])
    # The unchanged picture already raised this alarm.
    assert not alarms.genuine({**row, "alarms": [right]}, [["data_in_order", 0, "R", 3, 9]])


def test_lost_finds_and_false_alarms_are_judged_apart():
    place = ["replaced_bits", 0, "RGB", 0, 100]
    data = {"rows": dict.fromkeys("RGB", (0, 100)), "bytes": 5000}
    number = _hidden("RGB plane 0, random places, 10%")
    old = [_row(None, []), _row(number, [place], **data)]
    old += [_row(None, [place], "b"), _row(number, [place], "b", **data)]
    new = [_row(None, []), _row(number, [], **data)]
    new += [_row(None, [], "b"), _row(number, [], "b", **data)]
    assert [entry[2:] for entry in alarms.pairs(old, new)][1] == (True, False)
    table = alarms.compare(old, new)
    line = next(line for line in table.splitlines() if line.startswith("| artwork |"))
    assert "1 of 2 | 0.0%" in line and "| met | 100.0%" in line and line.endswith("| MISSED |")
    assert "0 of 1" in alarms.compare(old, old)
    with pytest.raises(ValueError, match="same pictures"):
        alarms.pairs(old, list(reversed(new)))


@pytest.mark.skipif(
    not (shutil.which("convert") and shutil.which("ffmpeg")) or os.name == "nt",
    reason="needs ImageMagick and FFmpeg",
)
@pytest.mark.parametrize("way", alarms.WAYS)
def test_programs_keep_few_values_for_each_color(way):
    y, x = np.mgrid[0:64, 0:256]
    rgb = np.dstack((x, x // 2 + y, 255 - x)).astype(np.uint8)
    made = alarms.reduced(rgb, way)
    most = 64 if "5-6-5" in way else 32 if "5-5-5" in way else 16
    assert made.shape == rgb.shape
    assert max(len(np.unique(made[:, :, channel])) for channel in range(3)) <= most
    assert np.abs(made.astype(int) - rgb).max() < 40


def _candidate(number, **more):
    chance = np.random.default_rng(number)
    picture = Image.fromarray(chance.integers(0, 256, (300, 300, 3), np.uint8))
    file = io.BytesIO()
    picture.save(file, "PNG")
    return {**collect.describe(f"help/C/{number}.png", file.getvalue()), **more}


def test_pictures_are_chosen_by_the_seed_alone(tmp_path):
    def chosen():
        return collect.Chosen(tmp_path, [])

    found = [_candidate(number) for number in range(8)]
    found.append({**found[0], "member": "help/de/0.png"})
    first = collect.choose(found, "screenshots", "help/C/", 5, "seed", chosen())
    again = collect.choose(found[::-1], "screenshots", "help/C/", 5, "seed", chosen())
    other = collect.choose(found, "screenshots", "help/C/", 5, "other", chosen())
    hashes = [[item["sha256"] for item in taken] for taken in (first, again, other)]
    assert len(set(hashes[0])) == 5 and hashes[0] == hashes[1] != hashes[2]
    assert collect.choose(found, "palette", "", 5, "seed", chosen()) == []


def test_a_known_or_similar_picture_is_left_out(tmp_path):
    chosen = collect.Chosen(tmp_path, [])
    picture = _candidate(1)
    assert chosen.add(picture, "screenshots")
    assert not chosen.add(picture, "screenshots")
    assert not chosen.add({**picture, "sha256": "other"}, "screenshots")
    assert chosen.repeated == 1


def test_the_sources_are_new_and_complete():
    plan = json.loads(collect.PLAN.read_text("utf-8"))
    used = {
        source.url.split("/pool/")[1].split("/")[2]
        for kind in ("images", "texts")
        for source in catalog.catalog(kind)[0]
        if "/pool/" in source.url
    }
    listed = set(plan["packages"])
    assert set(plan["groups"]) == set(collect.FITS)
    assert {name for g in plan["groups"].values() for name, _ in g["packages"]} == listed
    assert len(plan["groups"]["screenshots"]["packages"]) >= 20
    assert plan["groups"]["screenshots"]["each"] <= 25
    for place in plan["packages"].values():
        assert len(place["sha256"]) == 64 and place["file"].startswith("pool/")
    if not any(item.set == collect.NAME for item in catalog.catalog()[1]):
        assert not {place["file"].split("/")[3] for place in plan["packages"].values()} & used
