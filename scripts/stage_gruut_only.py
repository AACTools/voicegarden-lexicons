#!/usr/bin/env python3
"""Stage a gruut-only language for the ByT5 corpus under its 639-3 tag.

Four published languages — Russian, Czech, Catalan, Swahili — are built
straight from gruut, and their staging folders (ru, cs, ca, sw) hold only
gruut.tsv. build_corpus.py, the ByT5 corpus builder, reads
staging/<lang>/merged.tsv, so none of the four has ever reached the
models: not in v2, not in the first run on the word-family split.

This writes staging/<iso3>/merged.tsv from staging/<iso1>/gruut.tsv. It
does not touch the folder the published bundle is built from, and it
stages under a three-letter tag because that is what the models use for
every other language (deu, fra, spa, fas, swe, ...).

Two filters, both counted in merge-strategy.txt:

  - sense-numbered headwords. gruut flags homographs by numbering them:
    `а` and `а(2)`, `egypt` and `egypt(2)` (read the English way and the
    Swahili way), Russian `носками` with either stress. Every numbered
    headword also has a plain one. A one-answer-per-spelling model cannot
    use both, so the numbered variants go.
  - headwords with anything but letters, combining marks, hyphens,
    apostrophes and the middle dot. The Catalan apostrophe (`l'home`)
    and `·` (`col·legi`) are orthography and stay; `mp3 → m`,
    `d??ivoire`, `102letá` and abbreviations with a full stop go.

Hyphenated compounds stay (`кто-то`, `porta-veures`). An edge hyphen
marks a bound morpheme, which the corpus builder already keeps for
training only.

  scripts/stage_gruut_only.py ru:rus cs:ces ca:cat sw:swa
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SENSE = re.compile(r"\(\d+\)$")
# hyphen, apostrophes, the Catalan middle dot
KEEP = set("-'’ʼ·")
LICENSE = ("CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)")


def clean_word(word: str) -> str | None:
    if not word:
        return None
    for c in word:
        if unicodedata.category(c)[0] in "LM" or c in KEEP:
            continue
        return None
    return word


def stage(src: Path, dst: Path, name: str) -> dict:
    kept: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    dropped: Counter[str] = Counter()
    total = 0
    for line in (src / "gruut.tsv").read_text(encoding="utf-8").splitlines():
        word, _, pron = line.partition("\t")
        total += 1
        if SENSE.search(word):
            dropped["sense-numbered homograph variants"] += 1
            continue
        w = clean_word(word)
        if w is None:
            dropped["headwords with digits or symbols"] += 1
            continue
        p = " ".join(unicodedata.normalize("NFC", pron).split())
        if not w.strip() or not p:
            dropped["empty word or pronunciation"] += 1
            continue
        row = (w.strip(), p)
        if row in seen:
            dropped["exact duplicates"] += 1
            continue
        seen.add(row)
        kept.append(row)

    dst.mkdir(parents=True, exist_ok=True)
    (dst / "merged.tsv").write_text("".join(f"{w}\t{p}\n" for w, p in kept), encoding="utf-8")
    (dst / "merge-strategy.txt").write_text(
        f"gruut only, staged for the ByT5 corpus {dt.date.today().isoformat()} from "
        f"{src.relative_to(REPO).as_posix()}/gruut.tsv ({LICENSE}) by scripts/stage_gruut_only.py.\n"
        f"{len(kept):,} of {total:,} rows kept. Dropped: "
        + "; ".join(f"{n:,} {why}" for why, n in dropped.most_common()) + ".\n"
        "The published bundle is still built from that gruut.tsv and is unchanged; "
        "this directory exists so build_corpus.py sees the language.\n", encoding="utf-8")
    spellings = Counter(w for w, _ in kept)
    return {"language": name, "tag": dst.name, "source": src.name, "rows_in": total,
            "rows_kept": len(kept), "dropped": dict(dropped),
            "spellings_with_more_than_one_pronunciation": sum(1 for c in spellings.values() if c > 1),
            "bound_morphemes": sum(1 for w, _ in kept if w.startswith("-") or w.endswith("-"))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pairs", nargs="+", metavar="ISO1:ISO3", help="e.g. ru:rus")
    ap.add_argument("--staging", default=REPO / "staging", type=Path)
    args = ap.parse_args()
    names = {"ru": "Russian", "cs": "Czech", "ca": "Catalan", "sw": "Swahili"}
    for item in args.pairs:
        iso1, _, iso3 = item.partition(":")
        src, dst = args.staging / iso1, args.staging / iso3
        if not (src / "gruut.tsv").exists():
            print(f"{iso1}: no gruut.tsv in {src}")
            return 1
        if (src / "merged.tsv").exists():
            print(f"{iso1}: {src / 'merged.tsv'} exists; refusing to stage a language that "
                  "already feeds the corpus")
            return 1
        r = stage(src, dst, names.get(iso1, iso1))
        print(f"{r['language']} ({iso3}, from staging/{iso1}): {r['rows_kept']:,} of {r['rows_in']:,} rows; "
              f"dropped {r['dropped']}; {r['spellings_with_more_than_one_pronunciation']:,} spellings "
              f"with more than one pronunciation; {r['bound_morphemes']} bound morphemes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
