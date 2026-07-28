"""Command line front end for the keyword index."""

import argparse
import json
import sys

from . import index


def cmd_build(args):
    """Index a notes directory into a sqlite file."""
    try:
        stats = index.build(args.notes, args.db)
    except NotADirectoryError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(f"indexed {stats.notes} notes, {stats.terms} terms into {args.db}")
    if stats.skipped:
        print(f"skipped {stats.skipped} notes with no indexable terms")
    return 0


def cmd_search(args):
    """Run a top-k lookup against an existing index."""
    conn = index.connect(args.db)
    try:
        hits = index.search(conn, args.query, limit=args.limit)
    finally:
        conn.close()
    if args.json:
        payload = [
            {"path": hit.path, "score": hit.score, "snippet": hit.snippet}
            for hit in hits
        ]
        print(json.dumps(payload, indent=2))
    else:
        for hit in hits:
            print(f"{hit.score:0.3f}  {hit.path}")
            print(f"       {hit.snippet}")
    return 0 if hits else 1


def build_parser():
    """Assemble the argparse tree for build and search."""
    parser = argparse.ArgumentParser(
        prog="ragidx", description="Keyword index over local notes."
    )
    subs = parser.add_subparsers(dest="command", required=True)

    build = subs.add_parser("build", help="index a notes directory")
    build.add_argument("notes", help="directory of .md/.txt/.log notes")
    build.add_argument("--db", default="idx.db", help="sqlite path (default: idx.db)")
    build.set_defaults(func=cmd_build)

    search = subs.add_parser("search", help="run a top-k lookup")
    search.add_argument("query", help="words to look up")
    search.add_argument("--db", default="idx.db", help="sqlite path (default: idx.db)")
    search.add_argument("--limit", type=int, default=5, help="hits to return")
    search.add_argument("--json", action="store_true", help="emit JSON instead of text")
    search.set_defaults(func=cmd_search)
    return parser


def main(argv=None):
    """Parse argv and dispatch to the selected subcommand."""
    args = build_parser().parse_args(argv)
    return args.func(args)
