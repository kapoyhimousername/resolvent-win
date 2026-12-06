"""Command-line entry point for Resolvent.exe.

    Resolvent.exe                         opens the window
    Resolvent.exe --version               writes the version to a file or the console
    Resolvent.exe --self-test --out F     runs the built-in self-test and writes F (JSON)
    Resolvent.exe --engine --link ADDR    starts the test engine (used by the window only)
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from resolvent import identity


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=identity.APP_NAME, add_help=True)
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    parser.add_argument("--self-test", action="store_true", help="run the built-in self-test")
    parser.add_argument("--out", help="file for --self-test or --version output")
    parser.add_argument("--engine", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--link", help=argparse.SUPPRESS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.engine:
        if not args.link:
            return 2
        from resolvent.engine.main import run as run_engine

        return run_engine(args.link)
    if args.self_test:
        from resolvent.selftest import run as run_selftest

        return run_selftest(args.out)
    if args.version:
        text = f"{identity.APP_NAME} {identity.VERSION}\n"
        if args.out:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(text)
        elif sys.stdout is not None:
            sys.stdout.write(text)
        return 0
    from resolvent.gui.app import run_gui

    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
