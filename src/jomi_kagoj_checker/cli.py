# SPDX-License-Identifier: MIT
"""Command line interface: jomi-kagoj-checker check <file.json|file.csv>"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import check_batch, read_csv_records, render_text, summarize


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jomi-kagoj-checker",
        description="Audit Bangladesh plot/flat purchase documents for gaps and mismatches (offline).")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="Check one JSON object, a JSON list, or a CSV batch")
    check.add_argument("path", help="Path to .json or .csv file, or - for stdin JSON")
    check.add_argument("--lang", choices=["en", "bn"], default="en")
    check.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    check.add_argument("--strict", action="store_true",
                       help="Exit 2 when any case verdict is do_not_pay_yet")
    args = parser.parse_args(argv)

    text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8")
    if args.path.endswith(".csv"):
        records = read_csv_records(text)
    else:
        data = json.loads(text)
        records = data if isinstance(data, list) else [data]
    reports = check_batch(records)
    if args.json:
        print(json.dumps({"summary": summarize(reports),
                          "cases": [r.to_dict() for r in reports]},
                         ensure_ascii=False, indent=2))
    else:
        print(render_text(reports, lang=args.lang))
    if args.strict and any(r.verdict == "do_not_pay_yet" for r in reports):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
