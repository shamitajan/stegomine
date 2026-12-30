from __future__ import annotations

import argparse
from pathlib import Path

from . import __doc__ as description
from . import catalog, layouts, report, run


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tools.benchmark",
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="download the images, about 2.8 GB")
    fetch.add_argument("folder", type=Path)
    measure = commands.add_parser("run", help="measure one set of images")
    measure.add_argument("folder", type=Path)
    measure.add_argument("--set", choices=catalog.SETS, default="validation")
    measure.add_argument("--per-case", type=int, default=40, help="images per case and group")
    measure.add_argument("--output", type=Path, required=True)
    measure.add_argument("--workers", type=int)
    tables = commands.add_parser("report", help="print tables from saved results")
    tables.add_argument("results", type=Path)
    raw = commands.add_parser("layouts", help="count false hits of the raw data search")
    raw.add_argument("folder", type=Path)
    raw.add_argument("--set", choices=catalog.SETS, default="validation")
    raw.add_argument("--workers", type=int)
    commands.add_parser("cost", help="measure the time and memory of one analysis")
    options = parser.parse_args()

    if options.command == "fetch":
        catalog.fetch(options.folder)
    elif options.command == "run":
        run.run(options.folder, options.set, options.per_case, options.output, options.workers)
    elif options.command == "layouts":
        print(layouts.measure(options.folder, options.set, options.workers))
    elif options.command == "report":
        print(report.render(*run.read(options.results)))
    else:
        print("| Megapixels | Seconds | Extra memory at the peak |\n| --- | --- | --- |")
        for size, seconds, megabytes in run.cost():
            print(f"| {size} | {seconds:.2f} | {megabytes:.0f} MB |")


if __name__ == "__main__":
    main()
