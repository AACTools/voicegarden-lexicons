#!/usr/bin/env python3
"""For every staged lexicon, the recipe that made merged.tsv, verified.

merge_sources.py is not the last step for every language: some lexicons
are merged and then rewritten in place by a fold script, four are staged
from gruut by another script, and some came from a rented box with their
sources left behind. Nothing recorded which was which, so a source could
be fixed without the lexicon being made again (that happened to
Vietnamese: its tone derivation was corrected in the bundle's file and
not in the file the corpus is built from).

This runs each recipe in a scratch copy of the repository and compares
what it produces with the committed merged.tsv, byte for byte. The
result goes to audit/lexicon-recipes.json.

  python3 scripts/audit_lexicon_recipes.py             # verify, write the record
  python3 scripts/audit_lexicon_recipes.py --check     # exit 1 if a verified recipe stops reproducing

A recipe is a list of shell commands run from the root of the scratch
copy. A folder with no recipe is merged by merge_sources.py alone. The
English lexicons (scripts/build_english_accents.py) need kaikki's English
dump: runs-onboard/dumps/English.jsonl, downloaded by scripts/onboard_language.py.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRATCH = REPO / "runs-recipes"
OUT = REPO / "audit" / "lexicon-recipes.json"
MERGE = "python3 scripts/merge_sources.py {lang} --staging staging"


def merge(lang: str) -> str:
    return MERGE.format(lang=lang)


def merge(lang: str, *flags: str) -> str:
    return MERGE.format(lang=lang) + ("" if not flags else " " + " ".join(flags))


# lang: (commands, how the file was made). A folder not listed here is
# merged by merge_sources.py alone.
RECIPES: dict[str, tuple[list[str], str]] = {
    # merged, then a fold that rewrites the merged file in place
    "cym": ([merge("cym"), "python3 scripts/fold_welsh.py"], "merge, then scripts/fold_welsh.py, which rewrites the merged file"),
    "mal": ([merge("mal"), "python3 scripts/fold_malayalam.py"], "merge, then scripts/fold_malayalam.py, which rewrites the merged file"),
    "fin": ([merge("fin"), "python3 scripts/fold_finnish.py"], "merge, then scripts/fold_finnish.py, which rewrites the merged file"),
    "nor": ([merge("nor"), "python3 scripts/fold_norwegian.py"], "merge, then scripts/fold_norwegian.py, which rewrites the merged file"),
    "swe": ([merge("swe"), "python3 scripts/fold_swedish.py"],
            "merge (gruut primary, wiktionary.in-gruut.tsv behind it), then scripts/fold_swedish.py"),
    "afr": ([merge("afr"), "python3 scripts/fold_afrikaans.py"], "merge, then scripts/fold_afrikaans.py, which rewrites the merged file"),
    "nob": ([merge("nob"), "python3 scripts/fold_norwegian.py"], "merge, then scripts/fold_norwegian.py, which rewrites the merged file"),
    # the merge alone, but not with its automatic strategy or fills
    "ita": ([merge("ita", "--strategy", "gruut-only")], "merge with gruut primary and wikipron.in-gruut.tsv behind it"),
    "nld": ([merge("nld", "--strategy", "gruut-only")], "merge with gruut.folded.tsv primary and wikipron.in-gruut.tsv behind it"),
}
# lang: what else the merge alone reads, said in the record's `how`. A fill
# made by a script that leaves no recipe of its own would otherwise be
# recorded as bare merge_sources.py.
HOW_NOTE: dict[str, str] = {
    "est": " (cv-fill.tsv from scripts/align_cv_locale.sh)",
    "guj": " (kaikki.tsv from harvest_kaikki.py --fit staging/guj/wikipron.tsv)",
}
# English by accent: scripts/build_english_accents.py reads kaikki's English
# dump (kept outside the repository) and gruut's lexicon from staging/en (the
# American rows, and the stress they lend the British ones); merge_sources.py
# then makes merged.tsv from what it wrote.
ENGLISH_DUMP = "runs-onboard/dumps/English.jsonl"
RECIPES.update({
    tag: ([f"python3 scripts/build_english_accents.py --accents {tag} --dump {ENGLISH_DUMP}", merge(tag)],
          f"scripts/build_english_accents.py from kaikki's English dump ({ENGLISH_DUMP}, sha256 in the script), "
          "which writes kaikki.tsv and any *.in-kaikki.tsv, then the merge")
    for tag in ("eng-US", "eng-UK", "eng-AU", "eng-NZ", "eng-CA", "eng-Scotland", "eng-IN", "eng-IE", "eng-SG", "eng-ZA")})
# what a recipe needs from outside its own folder: gruut's lexicon, for the
# American rows and for the stress eng-UK carries over from them
RECIPE_EXTRA = {"eng-US": ["staging/en/gruut.tsv"], "eng-UK": ["staging/en/gruut.tsv"]}
# staged from another folder's gruut.tsv by one script, not merged
STAGED = {"cat": ("ca", "ca:cat"), "ces": ("cs", "cs:ces"), "rus": ("ru", "ru:rus"), "swa": ("sw", "sw:swa")}
# finished files whose sources are gone: nothing in the repository can remake them
NOT_REPRODUCED = {
    "spa-ES": "WikiPron's scrape of August 2026; upstream has since replaced the file (Castilian Spanish lists "
              "137,542 entries now against the 595,857 words here), so nothing reproduces it",
    "por-PT": "WikiPron's scrape of August 2026; upstream has since replaced the file (Portugal lists 87,240 entries "
              "now, giving 56,305 words, against the 64,757 here), so nothing reproduces it",
}


def sources_of(folder: Path) -> list[Path]:
    """what a recipe needs from a staging folder: everything but the lexicon
    itself, the benchmark models and their logs."""
    skip = {"merged.tsv", "merge-strategy.txt", "variants.tsv"}
    return [f for f in sorted(folder.iterdir()) if f.is_file() and f.name not in skip
            and not f.name.endswith((".fst", ".log", ".log.json"))]


def run_recipe(tree: Path, lang: str, commands: list[str], extra: list[Path]) -> tuple[bool, str]:
    for f in sources_of(REPO / "staging" / lang) + extra:
        (tree / f.relative_to(REPO)).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, tree / f.relative_to(REPO))
    for command in commands:
        r = subprocess.run(command, shell=True, cwd=tree, capture_output=True, text=True)
        if r.returncode:
            return False, f"{command} exited {r.returncode}: {(r.stderr or r.stdout).strip()[-200:]}"
    made, committed = tree / "staging" / lang / "merged.tsv", REPO / "staging" / lang / "merged.tsv"
    if not made.exists():
        return False, "the recipe wrote no merged.tsv"
    # the English dump is read where it is kept, not copied: 3.4 GB
    (tree / ENGLISH_DUMP).parent.mkdir(parents=True, exist_ok=True)
    if not (tree / ENGLISH_DUMP).exists() and (REPO / ENGLISH_DUMP).exists():
        (tree / ENGLISH_DUMP).symlink_to(REPO / ENGLISH_DUMP)
    if made.read_bytes() == committed.read_bytes():
        return True, ""
    def load(p: Path) -> dict[str, str]:
        d: dict[str, str] = {}
        for line in p.read_text(encoding="utf-8").splitlines():
            w, _, pron = line.partition("\t")
            d.setdefault(w, pron)
        return d
    a, b = load(made), load(committed)
    return False, (f"{len(set(b) - set(a)):,} words only in the committed file, {len(set(a) - set(b)):,} only in what the recipe makes, "
                   f"{sum(1 for w in set(a) & set(b) if a[w] != b[w]):,} read differently")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="exit 1 if a recipe recorded as verified no longer reproduces")
    ap.add_argument("--lang", nargs="*", help="only these folders (the record is not rewritten)")
    args = ap.parse_args()
    previous = {}
    if OUT.exists() and args.check:
        previous = json.loads(OUT.read_text(encoding="utf-8")).get("languages", {})

    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    shutil.copytree(REPO / "scripts", SCRATCH / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    record: dict[str, dict[str, object]] = {}
    for folder in sorted(p for p in (REPO / "staging").iterdir() if p.is_dir()):
        lang = folder.name
        if not (folder / "merged.tsv").exists() or (args.lang and lang not in args.lang):
            continue
        if lang in STAGED:
            parent, pair = STAGED[lang]
            commands, how = [f"python3 scripts/stage_gruut_only.py {pair}"], f"staged by scripts/stage_gruut_only.py from staging/{parent}/gruut.tsv"
            extra = sources_of(REPO / "staging" / parent)
        elif lang in RECIPES:
            commands, how = RECIPES[lang]
            extra = [REPO / f for f in RECIPE_EXTRA.get(lang, ())]
        else:
            commands, how, extra = [merge(lang)], "merge_sources.py alone" + HOW_NOTE.get(lang, ""), []
        if not sources_of(folder) and lang not in STAGED:
            record[lang] = {"reproduced": False, "recipe": [], "how": "finished file, no sources",
                            "why": NOT_REPRODUCED.get(lang, "no sources beside the lexicon"),
                            "words": sum(1 for _ in (folder / "merged.tsv").open())}
            print(f"{lang:10} {'DIFFERS':10} {record[lang]['words']:>8,} words  finished file, no sources  !! {record[lang]['why'][:110]}")
            continue
        ok, why = run_recipe(SCRATCH, lang, commands, extra)
        entry: dict[str, object] = {"reproduced": ok, "recipe": commands, "how": how,
                                    "words": sum(1 for _ in (folder / "merged.tsv").open())}
        if not ok:
            entry["why"] = why
        record[lang] = entry
        print(f"{lang:10} {'reproduced' if ok else 'DIFFERS':10} {entry['words']:>8,} words  {how[:64]}" + ("" if ok else f"  !! {why[:140]}"))

    summary = {
        "folders": len(record),
        "reproduced": sum(1 for v in record.values() if v["reproduced"]),
        "not_reproduced": sorted(k for k, v in record.items() if not v["reproduced"]),
    }
    if not args.lang:
        OUT.write_text(json.dumps({"summary": summary, "languages": record}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\n{summary['reproduced']} of {summary['folders']} lexicons reproduce byte for byte; wrote {OUT.relative_to(REPO)}")
    if args.check:
        lost = sorted(k for k, v in previous.items() if v.get("reproduced") and not record.get(k, {}).get("reproduced"))
        if lost:
            print("recipes that no longer reproduce: " + " ".join(lost))
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
