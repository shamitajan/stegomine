from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def _use_engine() -> None:
    """Put another version of STEGOMINE in front, before anything imports it."""
    if "--engine" in sys.argv:
        place = sys.argv.index("--engine")
        backend = Path(sys.argv[place + 1]).resolve()
        if not (backend / "stegomine" / "__init__.py").exists():
            sys.exit(f"{backend} is not the backend folder of STEGOMINE")
        del sys.argv[place : place + 2]
        os.environ["STEGOMINE_BENCHMARK_ENGINE"] = str(backend)
    # Worker processes start this module again and find the folder in the environment.
    if engine := os.environ.get("STEGOMINE_BENCHMARK_ENGINE"):
        sys.path.insert(0, engine)


_use_engine()

from . import __doc__ as description  # noqa: E402
from . import catalog, layouts, report, run, texts  # noqa: E402

NEW_SETS = ("validation-4", "test-4")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tools.benchmark",
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="download images and texts, about 15 GB in all")
    fetch.add_argument("folder", type=Path)
    fetch.add_argument("--set", choices=catalog.SETS, action="append", help="only this set")
    measure = commands.add_parser("run", help="measure one set of images")
    measure.add_argument("folder", type=Path)
    measure.add_argument("--set", choices=catalog.SETS, default="validation")
    measure.add_argument("--per-case", type=int, default=40, help="images per case and group")
    measure.add_argument("--output", type=Path, required=True)
    measure.add_argument("--workers", type=int)
    written = commands.add_parser("texts", help="hide real texts and search for them")
    written.add_argument("folder", type=Path)
    written.add_argument("--set", choices=catalog.TEXT_SETS, default="validation-3")
    written.add_argument("--per-case", type=int, default=200, help="pictures per case")
    written.add_argument("--per-analysis", type=int, default=0, help="also with all tests")
    written.add_argument("--output", type=Path, required=True)
    written.add_argument("--workers", type=int)
    classes = commands.add_parser("evaluate", help="separate kinds of hidden data and pictures")
    classes.add_argument("folder", type=Path)
    classes.add_argument("--set", choices=NEW_SETS, default="validation-4")
    classes.add_argument("--per-case", type=int, default=15, help="pictures per case and category")
    classes.add_argument("--per-text", type=int, default=20, help="pictures per text, in all")
    classes.add_argument("--output", type=Path, required=True)
    classes.add_argument("--workers", type=int)
    classes.add_argument("--searches", action="store_true", help="without the pixel tests")
    again = commands.add_parser("repeats", help="hide repeated data and search for it")
    again.add_argument("folder", type=Path)
    again.add_argument("--set", choices=catalog.SETS, action="append", required=True)
    again.add_argument("--per-case", type=int, default=5, help="pictures per case and category")
    again.add_argument("--clean", type=int, default=0, help="unchanged ones per category, or all")
    again.add_argument("--output", type=Path, required=True)
    again.add_argument("--workers", type=int)
    again.add_argument("--limit", type=float, help="another limit for the evidence")
    again.add_argument("--searches", action="store_true", help="without the pixel tests")
    false = commands.add_parser("alarms", help="false alarms and genuine finds of the pixel tests")
    false.add_argument("folder", type=Path)
    false.add_argument("--set", choices=catalog.SETS, action="append", required=True)
    false.add_argument("--output", type=Path, required=True)
    false.add_argument("--workers", type=int)
    both = commands.add_parser("compare-alarms", help="two saved results of `alarms`")
    both.add_argument("old", type=Path)
    both.add_argument("new", type=Path)
    gather = commands.add_parser("collect", help="choose validation-6 by its fixed rules, once")
    gather.add_argument("folder", type=Path)
    checked = commands.add_parser("audit", help="check that the sets have nothing in common")
    checked.add_argument("folder", type=Path)
    checked.add_argument("--set", choices=catalog.SETS, action="append", help="compare this set")
    checked.add_argument("--workers", type=int)
    timed = commands.add_parser("performance", help="time and memory at several sizes, on Linux")
    timed.add_argument("folder", type=Path)
    timed.add_argument("--set", choices=catalog.SETS, default="validation-4")
    against = commands.add_parser("compare-texts", help="two saved results of `texts`")
    against.add_argument("old", type=Path)
    against.add_argument("new", type=Path)
    searches = commands.add_parser("compare-searches", help="two saved results of `evaluate`")
    searches.add_argument("old", type=Path)
    searches.add_argument("new", type=Path)
    tables = commands.add_parser("report", help="print tables from saved results")
    tables.add_argument("results", type=Path)
    shown = commands.add_parser("rates", help="write the rates that the application shows")
    shown.add_argument("tests", type=Path, help="results of `run`")
    shown.add_argument("texts", type=Path, help="results of `texts`")
    raw = commands.add_parser("layouts", help="count false hits of the raw data search")
    raw.add_argument("folder", type=Path)
    raw.add_argument("--set", choices=catalog.SETS, default="validation")
    raw.add_argument("--workers", type=int)
    commands.add_parser("cost", help="measure the time and memory of one analysis")
    parser.epilog = "--engine FOLDER measures the STEGOMINE in another backend folder."
    options = parser.parse_args()

    if options.command == "fetch":
        catalog.fetch(options.folder, options.set or catalog.SETS)
    elif options.command == "run":
        run.run(options.folder, options.set, options.per_case, options.output, options.workers)
    elif options.command == "texts":
        texts.run(
            options.folder,
            options.set,
            options.per_case,
            options.per_analysis,
            options.output,
            options.workers,
        )
    elif options.command == "evaluate":
        # Versions before 1.5.0 do not have every part that this command measures.
        from . import evaluate

        evaluate.run(
            options.folder,
            options.set,
            options.per_case,
            options.per_text,
            options.output,
            options.workers,
            not options.searches,
        )
    elif options.command == "repeats":
        from . import repeats

        repeats.run(
            options.folder,
            options.set,
            options.per_case,
            options.clean,
            options.output,
            options.workers,
            not options.searches,
            options.limit,
        )
    elif options.command == "alarms":
        from . import alarms

        alarms.run(options.folder, options.set, options.output, options.workers)
    elif options.command == "compare-alarms":
        from .alarms import compare

        print(compare(*(run.read(path)[1] for path in (options.old, options.new))))
    elif options.command == "collect":
        from . import collect

        collect.collect(options.folder)
    elif options.command == "audit":
        from . import audit

        print(audit.audit(options.folder, options.set or NEW_SETS, options.workers))
    elif options.command == "performance":
        from . import performance

        print(performance.performance(options.folder, options.set))
    elif options.command == "compare-texts":
        print(texts.compare(*(run.read(path)[1] for path in (options.old, options.new))))
    elif options.command == "compare-searches":
        from .searches_report import compare

        print(compare(run.read(options.old), run.read(options.new)))
    elif options.command == "rates":
        # Older versions that --engine measures do not hold this table.
        from . import rates

        rates.write(options.tests, options.texts)
    elif options.command == "layouts":
        print(layouts.measure(options.folder, options.set, options.workers))
    elif options.command == "report":
        header, rows = run.read(options.results)
        if header.get("kind") == "repeats":
            from .repeats_report import render

            print(render(header, rows))
            return
        if not header.get("pixel_tests", True):
            parser.error("results without the pixel tests need compare-searches")
        render = texts.render if "per_analysis" in header else report.render
        if header.get("kind") == "evaluate":
            from .evaluate_report import render
        print(render(header, rows))
    else:
        print("| Megapixels | Seconds | Extra memory at the peak |\n| --- | --- | --- |")
        for size, seconds, megabytes in run.cost():
            print(f"| {size} | {seconds:.2f} | {megabytes:.0f} MB |")


if __name__ == "__main__":
    main()
