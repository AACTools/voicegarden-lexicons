#!/usr/bin/env python3
"""Build the coverage ledger: audit/coverage-ledger.json.

One record per language for every language in the training corpus, on
either Wikipedia speaker list, or with a Wiktionary dictionary of at
least 500 entries. Each says whether it is in the corpus (tag, rows),
has a bundle, has an audited TTS voice, how many people speak it, how
much Wiktionary holds, and a tier:

  speakers    on a Wikipedia speaker list (about 50 million+ speakers)
  harvestable not in the corpus, but Wiktionary has >= 500 entries
  archive     in the corpus and on neither list

Three steps, each a script in scripts/coverage_ledger/:
  fetch_inputs.py       public read-only sources -> runs-coverage/ (git-ignored)
  resolve_kaikki_iso.py Wiktionary's language table -> ISO 639-3 for each dictionary
  build_ledger.py       the ledger -> runs-coverage/coverage-ledger.{json,md}
  render_doc.py         docs/coverage-ledger.md, from the ledger and audit/onboarded.json
then the JSON is copied to audit/coverage-ledger.json and
scripts/coverage_ledger/render_doc.py writes docs/coverage-ledger.md from it
and audit/onboarded.json.

  python3 scripts/build_coverage_ledger.py            # refetch and rebuild
  python3 scripts/build_coverage_ledger.py --no-fetch # rebuild from the cache
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent / "coverage_ledger"
CACHE = REPO / "runs-coverage"
OUT = REPO / "audit" / "coverage-ledger.json"


def run(script: Path) -> None:
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    print(f"{script.name}: exit {r.returncode}" + (f"  {tail[-1][:150]}" if tail else ""))
    if r.returncode:
        print("\n".join((r.stdout + r.stderr).strip().splitlines()[-25:]))
        raise SystemExit(r.returncode)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-fetch", action="store_true", help="reuse runs-coverage/ instead of refetching")
    args = ap.parse_args()
    if not args.no_fetch or not (CACHE / "_build_tables.json").exists():
        run(HERE / "fetch_inputs.py")
    sys.path.insert(0, str(HERE))
    import fetch_inputs
    fetch_inputs.write_build_tables()      # build.py may have gained bundles since the cache
    # resolve_kaikki_iso.py deletes its input (the expanded Wiktionary table) when
    # done, so without a refetch it can only run if it never ran before
    if not (CACHE / "_kaikki_iso.json").exists() or (CACHE / "_wikt_langs_raw.txt").exists():
        run(HERE / "resolve_kaikki_iso.py")
    run(HERE / "build_ledger.py")
    ledger = json.loads((CACHE / "coverage-ledger.json").read_text(encoding="utf-8"))
    # the page is rendered from the committed copy, so that has to be the
    # new ledger: rendered first, it always showed the previous build
    shutil.copyfile(CACHE / "coverage-ledger.json", OUT)
    run(HERE / "render_doc.py")
    langs, s = ledger["languages"], ledger["summary"]
    from collections import Counter
    print(f"\n{OUT.relative_to(REPO)}: {len(langs)} records | status {dict(Counter(r['status'] for r in langs))} | "
          f"tier {dict(Counter(r['tier'] for r in langs))}")
    living_absent = [r for r in langs if r["status"] == "absent" and r.get("language_type") == "living"]
    print(f"living languages absent: {len(living_absent)}; with >= 5,000 Wiktionary entries: "
          f"{sum(1 for r in living_absent if (r.get('kaikki_entries') or 0) >= 5000)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
