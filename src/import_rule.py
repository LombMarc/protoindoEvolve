#!/usr/bin/env python
"""
Import a phonetic rules .txt file (the "pattern > "replacement";" notation)
directly into the SQLite database, bypassing the running server.

Usage:
    python import_rules_cli.py PIEtoPGMCregex.txt
    python import_rules_cli.py PIEtoPGMCregex.txt --initial-stage PIE
    python import_rules_cli.py PIEtoPGMCregex.txt --dry-run
"""
import argparse
from rule_import import parse_rules_text, import_segments
import models_sqlite as models


def main():
    parser = argparse.ArgumentParser(description="Import a phonetic rules text file.")
    parser.add_argument("file", help="Path to the rules .txt file")
    parser.add_argument(
        "--initial-stage", default="PIE",
        help="Stage name for rules before the first '# A > B:' header (default: PIE)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Parse and print the plan without writing to the database",
    )
    args = parser.parse_args()

    with open(args.file, "r", encoding="utf-8") as f:
        text = f.read()

    segments = parse_rules_text(text, initial_source_stage=args.initial_stage)

    print(f"Parsed {len(segments)} block(s):")
    for seg in segments:
        print(f"  [{seg['source']} -> {seg['target']}] '{seg['law_name']}': {len(seg['rules'])} rule(s)")
        if args.dry_run:
            for pattern, replacement in seg["rules"]:
                print(f"      {pattern!r} -> {replacement!r}")

    if args.dry_run:
        print("\nDry run only — nothing was written.")
        return

    summary = import_segments(models, segments)
    print("\nDone:", summary)


if __name__ == "__main__":
    main()