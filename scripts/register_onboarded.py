#!/usr/bin/env python3
"""Register harvested languages as bundles in build.py and in the README.

scripts/onboard_batch.py leaves build.py's EXTRAS table and the README for
a reviewed edit. This makes that edit from the records. Every language that
audit/onboarded.json counts as onboarded, and that build.py does not carry
yet, gets a bundle whose note holds its measured holdout score; a bundle's
id is its ISO 639-1 code where it has one, else its 639-3 code. A language
already registered is left alone, so a note edited by hand stays as it was.

No fold: with Wiktionary as the only source, its notation is the
language's own, and a fold has a purpose only when there is a real voice
to match. CAVEATS carries what the review of each harvest found; add to it
when a language needs something said about it.

  python3 scripts/register_onboarded.py            # edit build.py and README.md
  python3 scripts/register_onboarded.py --dry-run  # say what would change
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ANCHOR = "}\n\n# NOTE: per-language Phonetisaurus WFSTs are a planned addition"
PARAGRAPH = re.compile(r"^(?:Seventeen more|\d+) Wiktionary-sourced bundles \(CC BY-SA 4\.0\) were added on \d{4}-\d\d-\d\d.*$", re.M)

ABJAD = ("the guesser is weak here (g2p {g:.0f}% exact): the Arabic script leaves most vowels unwritten, "
         "as for every Arabic variety; use the dictionary tier")
CAVEATS: dict[str, str] = {
    "afb": ABJAD + ". It gets nothing right on held-out words although it reproduces the words it was trained on: "
                   "every held-out word has an unwritten vowel it cannot guess",
    "apc": ABJAD, "aeb": ABJAD, "arz": ABJAD,
    "kas": "two scripts share this lexicon (Perso-Arabic and Devanagari)",
    "snd": "two scripts share this lexicon (Perso-Arabic and Devanagari); the guesser is weak (g2p {g:.0f}% exact)",
    "ain": "two scripts share this lexicon (Latin and katakana)",
    "jje": "Hangul syllables are single characters to the guesser, which with this few words cannot generalise "
           "between them (g2p {g:.0f}% exact)",
    "xho": "Wiktionary writes Xhosa stress as an acute accent on the vowel and breathy vowels with a diaeresis "
           "below; 180 distinct symbols in {n} words, so the guesser is weak (g2p {g:.0f}% exact)",
    "tuk": "the guesser is weak here (g2p {g:.0f}% exact): Wiktionary's IPA does not follow the spelling consistently",
    "bre": "the guesser is weak here (g2p {g:.0f}% exact): several dialect conventions share this lexicon",
    "ket": "the guesser is weak here (g2p {g:.0f}% exact, {per:.0f}% PER)",
    "syc": "the guesser is weak here (g2p {g:.0f}% exact): the Syriac script leaves most vowels unwritten, "
           "as Arabic and Hebrew do; use the dictionary tier",
    "okm": "the guesser cannot work here (g2p {g:.0f}% exact): Wiktionary's IPA for Middle Korean is a "
           "romanisation with accent marks, not phones",
    "nci": "the guesser is weak here (g2p {g:.0f}% exact): Wiktionary marks stress two ways in Classical Nahuatl, "
           "with ˈ and with an acute accent",
}


def extras() -> dict[str, dict]:
    """build.py's EXTRAS table, by bundle id."""
    for node in ast.parse((REPO / "build.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.AnnAssign):
            node = ast.Assign(targets=[node.target], value=node.value)
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "EXTRAS" for t in node.targets) \
                and isinstance(node.value, ast.Dict):
            return {k.value: ast.literal_eval(v) for k, v in zip(node.value.keys, node.value.values) if isinstance(k, ast.Constant)}
    raise SystemExit("EXTRAS not found in build.py")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    ledger = {r["iso3"]: r for r in json.loads((REPO / "audit" / "coverage-ledger.json").read_text(encoding="utf-8"))["languages"]}
    onboarded = json.loads((REPO / "audit" / "onboarded.json").read_text(encoding="utf-8"))
    have = extras()
    entries: list[str] = []
    listing: list[tuple[str, int]] = []
    for iso, rec in sorted(onboarded.items(), key=lambda kv: -kv[1].get("rows", 0)):
        if rec.get("status") != "onboarded":
            continue
        info = ledger.get(iso, {})
        name, bid = info.get("name") or rec["name"], info.get("iso1") or iso
        rows, bench = rec.get("rows", 0), rec.get("holdout") or {}
        g, p = bench.get("g2p", {}), bench.get("p2g", {})
        listing.append((bid, rows))
        if bid in have:
            if have[bid].get("path") != f"staging/{iso}/merged.tsv":
                raise SystemExit(f"{iso}: its bundle id '{bid}' is already {have[bid].get('path')}")
            continue                                   # registered: a note edited by hand stays as it is
        if not (REPO / "staging" / iso / "merged.tsv").is_file():
            raise SystemExit(f"{iso}: onboarded, but staging/{iso}/merged.tsv is missing")
        note = (f"Wiktionary's own notation, stress kept; no fold (no audited voice). "
                f"Holdout guesser: g2p {g['exact']:.0f}% exact, {g['per']:.1f}% PER; p2g {p['exact']:.0f}% exact.")
        if iso in CAVEATS:
            caveat = CAVEATS[iso].format(g=g["exact"], per=g["per"], n=rows)
            note += " " + caveat[0].upper() + caveat[1:] + "."
        if info.get("language_type") and info["language_type"] != "living":
            note += f" A {info['language_type']} language in Wiktionary's classification."
        lines = [f'    "{bid}": {{"kind": "staging", "bcp47": "{bid}", "name": "{name}",',
                 f'           "path": "staging/{iso}/merged.tsv", "kaikki": True,',
                 f'           "source": "kaikki:{rec["name"]} (English Wiktionary extraction)",']
        if rows < 1000:
            lines.append(f'           "small": "thin extraction ({rows:,} words) — the dictionary carries these words",')
        lines.append(f'           "note": {json.dumps(note, ensure_ascii=False)}}},')
        entries.append("\n".join(lines))
        have[bid] = {"path": f"staging/{iso}/merged.tsv"}
    ids = [e.split('"')[1] for e in entries]
    print(f"{len(listing)} harvested languages on record; {len(entries)} not yet registered: {' '.join(ids) or 'none'}")

    readme = (REPO / "README.md").read_text(encoding="utf-8")
    m = PARAGRAPH.search(readme)
    if not m:
        raise SystemExit("README: the paragraph listing harvested bundles was not found")
    end = m.end()                  # the paragraph is one line, wherever its sentence ends
    big, rest = listing[:25], listing[25:]
    para = (f"{len(listing)} Wiktionary-sourced bundles (CC BY-SA 4.0) were added on 2026-11-29 and 2026-11-30 by `scripts/onboard_batch.py`, "
            "in three harvests: the living languages' dictionaries of at least 5,000 entries, then of at least 500, then the "
            "historical, extinct and constructed ones: "
            + ", ".join(f"{bid} {rows:,}" for bid, rows in big)
            + (f"; and {len(rest)} more with 500 to {rest[0][1]:,} words each" if rest else "")
            + ". They are in Wiktionary's own notation with stress kept, and are not in the ByT5 models until the next corpus "
              "rebuild and retrain. docs/coverage-ledger.md has every one with its score and what each harvest found.\n")
    if args.dry_run:
        print("dry run: nothing written; the README paragraph would list "
              f"{len(big)} bundles by size and {len(rest)} more in one clause")
        return 0
    if entries:
        build = (REPO / "build.py").read_text(encoding="utf-8")
        assert build.count(ANCHOR) == 1
        block = ("    # Harvested 2026-11-29 by scripts/onboard_batch.py from the coverage ledger and\n"
                 "    # registered by scripts/register_onboarded.py: each note holds the measured\n"
                 "    # holdout score, and what the review found where something had to be said.\n"
                 + "\n".join(entries) + "\n")
        build = build.replace(ANCHOR, block + ANCHOR)
        ast.parse(build)
        (REPO / "build.py").write_text(build, encoding="utf-8")
    (REPO / "README.md").write_text(readme[:m.start()] + para + readme[end:], encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
