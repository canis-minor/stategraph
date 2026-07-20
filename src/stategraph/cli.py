"""The ``stategraph`` command.

    stategraph inspect run.yaml     # print a semantic summary

``explain`` and ``diff`` are reserved for future work (the library functions
``explain_claim`` and ``compare`` already exist; only the CLI surface is deferred).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .inspector import inspect_text
from .loader import load_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stategraph", description="Inspect a semantic run.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_inspect = sub.add_parser("inspect", help="print a semantic summary of a run")
    p_inspect.add_argument("run", type=Path, help="a StateGraph run file (.yaml/.json)")

    # Reserved for future work — recognized so the surface is discoverable.
    sub.add_parser("explain", help="(reserved) provenance chain for one decision")
    sub.add_parser("diff", help="(reserved) semantic changes between two runs")

    args = parser.parse_args(argv)

    if args.cmd == "inspect":
        if not args.run.exists():
            print(f"no such file: {args.run}", file=sys.stderr)
            return 1
        print(inspect_text(load_run(args.run)))
        return 0

    if args.cmd in ("explain", "diff"):
        print(f"`stategraph {args.cmd}` is reserved for future work.", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
