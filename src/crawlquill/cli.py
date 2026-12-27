from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import FetchError, __version__, convert, scrape


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="crawlquill", description="Turn a web page into clean Markdown.")
    parser.add_argument("source", help="URL, HTML file, or - for standard input")
    parser.add_argument("-o", "--output", type=Path, help="write to a file instead of the terminal")
    parser.add_argument("--full", action="store_true", help="keep navigation, footers and sidebars")
    parser.add_argument("--json", action="store_true", help="print metadata and Markdown as JSON")
    parser.add_argument("--stats", action="store_true", help="report estimated token savings")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    try:
        if args.source.startswith(("http://", "https://")):
            document = scrape(args.source, full=args.full)
        elif args.source == "-":
            document = convert(sys.stdin.read(), full=args.full)
        else:
            document = convert(Path(args.source).read_text(encoding="utf-8"), full=args.full)
    except (FetchError, OSError) as error:
        print(f"crawlquill: {error}", file=sys.stderr)
        return 1

    output = json.dumps(document.as_dict(), indent=2, ensure_ascii=False) + "\n" if args.json else document.markdown
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    if args.stats:
        print(
            f"\n~{document.source_tokens:,} tokens of HTML -> ~{document.tokens:,} of Markdown "
            f"({document.saved:.0%} saved)",
            file=sys.stderr,
        )
    return 0
