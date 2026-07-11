"""Command line entry point for logrot."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .rotate import parse_size, rotate_dir, should_rotate
from .store import RotationStore

DEFAULT_PATTERN = "*.log"
STAMP_FORMAT = "%Y%m%dT%H%M%S"


def build_parser():
    parser = argparse.ArgumentParser(
        prog="logrot", description="rotate nginx access logs by size"
    )
    parser.add_argument("--dir", required=True, help="directory with live log files")
    parser.add_argument(
        "--max-bytes", default="10485760", help="rotate at or above this size"
    )
    parser.add_argument("--keep", type=int, default=7, help="archives kept per source")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN, help="glob for live files")
    parser.add_argument("--db", default=None, help="sqlite index path")
    parser.add_argument("--dry-run", action="store_true", help="report only")
    parser.add_argument("--json", action="store_true", help="machine readable summary")
    return parser


def run(args):
    max_bytes = parse_size(args.max_bytes)
    if args.keep < 1:
        raise ValueError("--keep must be at least 1")
    directory = Path(args.dir)
    if not directory.is_dir():
        raise ValueError(f"not a directory: {directory}")
    stamp = datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    summary = {"rotated": [], "pruned": [], "dry_run": bool(args.dry_run)}
    if args.dry_run:
        for entry in sorted(directory.glob(args.pattern)):
            if entry.is_file() and should_rotate(entry, max_bytes):
                summary["rotated"].append(
                    {"source": str(entry), "bytes": entry.stat().st_size}
                )
        return summary
    db_path = Path(args.db) if args.db else directory / ".logrot.sqlite3"
    with RotationStore(db_path) as store:
        for rotation in rotate_dir(directory, args.pattern, max_bytes, stamp=stamp):
            store.record(rotation.source, rotation.archive, rotation.bytes_in, stamp)
            summary["rotated"].append(
                {
                    "source": str(rotation.source),
                    "archive": str(rotation.archive),
                    "bytes": rotation.bytes_in,
                }
            )
            summary["pruned"].extend(store.prune(rotation.source, args.keep))
    return summary


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        summary = run(args)
    except ValueError as exc:
        print(f"logrot: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for item in summary["rotated"]:
            target = item.get("archive", "(dry run)")
            print(f"rotated {item['source']} -> {target}")
        for path in summary["pruned"]:
            print(f"pruned {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
