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


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tools.benchmark",
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="download images and texts, about 10 GB in all")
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
    against = commands.add_parser("compare-texts", help="two saved results of `texts`")
    against.add_argument("old", type=Path)
    against.add_argument("new", type=Path)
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
    elif options.command == "compare-texts":
        print(texts.compare(*(run.read(path)[1] for path in (options.old, options.new))))
    elif options.command == "rates":
        # Older versions that --engine measures do not hold this table.
        from . import rates

        rates.write(options.tests, options.texts)
    elif options.command == "layouts":
        print(layouts.measure(options.folder, options.set, options.workers))
    elif options.command == "report":
        header, rows = run.read(options.results)
        render = texts.render if "per_analysis" in header else report.render
        print(render(header, rows))
    else:
        print("| Megapixels | Seconds | Extra memory at the peak |\n| --- | --- | --- |")
        for size, seconds, megabytes in run.cost():
            print(f"| {size} | {seconds:.2f} | {megabytes:.0f} MB |")


if __name__ == "__main__":
    main()
