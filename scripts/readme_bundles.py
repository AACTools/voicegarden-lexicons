#!/usr/bin/env python3
"""Regenerate the README's bundle list and size line from a build's manifest.

  python3 scripts/readme_bundles.py dist/lexicons.json           # rewrite the two blocks
  python3 scripts/readme_bundles.py dist/lexicons.json --check    # exit 1 if they are stale

The README lists every bundle of the base tier: its code, which links to that
bundle in the latest release, its language name, its BCP-47 tag and its word
count. The link carries no version, so it stays right from release to release;
only the counts change, and this script brings them up to date. It writes
between the markers in README.md and leaves everything else alone:
  <!-- sizes:start -->   the one-line summary under "How large"
  <!-- bundles:start -->  the table under "All bundles"
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
README = REPO / "README.md"
DOWNLOAD = "https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/"
BLOCKS = {
    "sizes": re.compile(r"(<!-- sizes:start -->\n).*?(<!-- sizes:end -->)", re.S),
    "bundles": re.compile(r"(<!-- bundles:start -->\n).*?(<!-- bundles:end -->)", re.S),
}


def sizes(entries: list[dict]) -> str:
    words = sorted(e["entries"] for e in entries)
    return (f"The current build has {len(entries)} bundles with {sum(words):,} words in all. "
            f"Half of the bundles hold fewer than {round(statistics.median(words), -2):,} words; "
            f"{sum(w >= 100_000 for w in words)} hold 100,000 or more. "
            f"[Every bundle is listed below](#all-bundles), with its language name; "
            f"each code there links to that bundle in the latest release.\n")


def table(entries: list[dict]) -> str:
    rows = ["| Code | Language | BCP-47 | Words |", "|---|---|---|---|"]
    for e in sorted(entries, key=lambda e: e["lang"]):
        code = e["lang"]
        name = (e.get("name") or code).replace("|", "\\|")
        rows.append(f"| [`{code}`]({DOWNLOAD}{e['file']}) | {name} | `{e.get('bcp47', '')}` | {e['entries']:,} |")
    return "\n".join(rows) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path, help="lexicons.json of a build (dist/lexicons.json at release time)")
    ap.add_argument("--check", action="store_true", help="compare with the README; exit 1 if it is stale")
    args = ap.parse_args()
    entries = json.loads(args.manifest.read_text(encoding="utf-8"))["languages"]
    before = README.read_text(encoding="utf-8")
    after = before
    for name, made in (("sizes", sizes(entries)), ("bundles", table(entries))):
        pattern = BLOCKS[name]
        if not pattern.search(after):
            raise SystemExit(f"README: no <!-- {name}:start --> block")
        after = pattern.sub(lambda m: m.group(1) + made + m.group(2), after, count=1)
    if args.check:
        if after != before:
            print("README: the size line and bundle list are stale; run this script without --check")
            return 1
        print(f"README: the size line and bundle list are current ({len(entries)} bundles)")
        return 0
    README.write_text(after, encoding="utf-8")
    print(f"README: wrote the size line and {len(entries)} bundles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
