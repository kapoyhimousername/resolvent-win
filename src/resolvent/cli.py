"""Command-line entry point for Resolvent.exe.

    Resolvent.exe                         opens the window
    Resolvent.exe --version               writes the version to a file or the console
    Resolvent.exe --self-test --out F     runs the built-in self-test and writes F (JSON)
    Resolvent.exe --engine --link ADDR    starts the test engine (used by the window only)
    Resolvent.exe --test [options]        runs a test without the window (see --help)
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
    parser.add_argument("--test", action="store_true", help="run a test without the window")
    parser.add_argument("--layout-check", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--ui-test", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--profile", default="quick", help="quick, standard, thorough, or overnight")
    parser.add_argument("--resolvers", default="default",
                        help="'default', 'all', or resolver ids separated by commas")
    parser.add_argument("--protocols", default="udp,doh", help="udp, tcp, dot, doh, doh3, doq, separated by commas")
    parser.add_argument("--family", default="auto", choices=["auto", "ipv4", "ipv6", "both"])
    parser.add_argument("--budget", choices=["household", "mobile"], help="the pace (chosen from the network)")
    parser.add_argument("--log", help="file for the progress lines of --test")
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
    if args.ui_test:
        from resolvent.gui.uitest import run as run_ui_test

        return run_ui_test(args.out)
    if args.layout_check:
        from resolvent.gui.layoutcheck import run as run_layout

        return run_layout(args.out)
    if args.test:
        from resolvent.headless import main as run_headless

        return run_headless(args.profile, args.resolvers, args.protocols, args.family, args.budget, args.out,
                            args.log)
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
