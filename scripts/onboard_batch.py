#!/usr/bin/env python3
"""Onboard many Wiktionary languages at once, in parallel.

  scripts/onboard_batch.py --from-ledger --min-entries 5000 [--workers 4] [--any-type]
  scripts/onboard_batch.py --candidates list.json [--only mkd,bul]

--from-ledger takes every living language that audit/coverage-ledger.json
lists as absent with a Wiktionary dictionary of at least --min-entries
senses (its "harvestable" tier); --candidates takes a JSON list of
{"name", "iso3"} instead.

Each language runs through scripts/onboard_language.py (harvest, merge,
validate, benchmark) in a pool of workers. Two files are shared, so they
are updated afterwards, one language at a time: results/metrics.json gets
the holdout metrics (the rows bench_lang.sh writes), langs.json gets the
new tags, and audit/onboarded.json records what each harvest found.
Prints a table. Nothing is committed; build.py's EXTRAS
table and the README are left for a reviewed edit.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REPORTS = REPO / "runs-onboard" / "reports"


def from_ledger(min_entries: int, any_type: bool = False) -> list[dict]:
    """Living languages by default; with any_type also the historical,
    extinct and constructed ones (Latin, Old Norse, Classical Syriac).
    Translingual is never taken: it is not a language, but symbols and
    taxonomic names, and has no pronunciation lexicon."""
    L = json.load(open(REPO / "audit" / "coverage-ledger.json", encoding="utf-8"))["languages"]
    c = [r for r in L if r["status"] == "absent" and (r.get("kaikki_entries") or 0) >= min_entries
         and r.get("kaikki_lang_name") and r.get("iso3") and r["iso3"] != "mul"
         and (any_type or r.get("language_type") == "living")]
    c.sort(key=lambda r: -(r["kaikki_entries"] or 0))
    return [{"name": r["kaikki_lang_name"], "iso3": r["iso3"], "iso1": r.get("iso1"), "entries": r["kaikki_entries"]} for r in c]


def merge_shared(done: list[tuple[dict, int]]) -> None:
    """results/metrics.json and langs.json, one language at a time."""
    metrics_path = REPO / "results" / "metrics.json"
    try:
        rows = json.load(open(metrics_path, encoding="utf-8"))
    except Exception:
        rows = []
    langs_path = REPO / "langs.json"
    raw = langs_path.read_text(encoding="utf-8")
    langs = json.loads(raw, object_pairs_hook=OrderedDict)
    for cand, rc in done:
        if rc:
            continue
        iso = cand["iso3"]
        rep = json.load(open(REPORTS / f"{iso}.json", encoding="utf-8"))
        bench = rep.get("bench") or {}
        if "g2p" in bench and "p2g" in bench:
            row = next((r for r in rows if r.get("lang") == iso), None)
            if row is None:
                row = {"lang": iso}
                rows.append(row)
            row.update(entries=rep["merge"]["rows"], g2p=bench["g2p"], p2g=bench["p2g"])
        if iso not in langs["languages"]:
            langs["languages"][iso] = OrderedDict([("aliases", [iso]), ("bcp47", cand.get("iso1") or iso)])
    metrics_path.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    langs_path.write_text(json.dumps(langs, ensure_ascii=False, indent=1), encoding="utf-8")


def record(done: list[tuple[dict, int]]) -> None:
    """audit/onboarded.json: what onboarding found, per language, so the
    ledger can tell languages with no pronunciations from ones not yet
    harvested. The ledger's Wiktionary counts are senses; only a harvest
    shows how many carry a pronunciation."""
    path = REPO / "audit" / "onboarded.json"
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:
        data = {}
    for cand, rc in done:
        try:
            rep = json.load(open(REPORTS / f"{cand['iso3']}.json", encoding="utf-8"))
        except Exception:
            continue
        h = rep.get("harvest") or {}
        entry = {"name": cand["name"], "date": rep.get("date"), "entries": h.get("entries"),
                 "with_pronunciation": h.get("with_ipa"), "rows": (rep.get("merge") or {}).get("rows", h.get("rows", 0))}
        if rc == 0:
            entry["status"] = "onboarded"
            entry["holdout"] = rep.get("bench")
        else:
            entry["status"] = "too few pronunciations" if rep.get("failed") else "failed"
            entry["why"] = rep.get("failed") or rep.get("skipped")
        data[cand["iso3"]] = entry
    path.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from-ledger", action="store_true")
    ap.add_argument("--min-entries", type=int, default=5000)
    ap.add_argument("--candidates", type=Path)
    ap.add_argument("--only")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--skip-bench", action="store_true")
    ap.add_argument("--any-type", action="store_true", help="also historical, extinct and constructed languages")
    args = ap.parse_args()
    if args.from_ledger:
        cands = from_ledger(args.min_entries, args.any_type)
    elif args.candidates:
        cands = json.load(open(args.candidates, encoding="utf-8"))
    else:
        ap.print_usage()
        return 2
    if args.only:
        want = set(args.only.split(","))
        cands = [c for c in cands if c["iso3"] in want]
    cands = [c for c in cands if not (REPO / "staging" / c["iso3"] / "wf-p2g.fst").exists()]
    print(f"{len(cands)} languages to onboard, {args.workers} workers", flush=True)

    def run(c: dict) -> tuple[dict, int]:
        cmd = [sys.executable, str(REPO / "scripts" / "onboard_language.py"), "--name", c["name"], "--iso", c["iso3"]]
        if args.skip_bench:
            cmd.append("--skip-bench")
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else f"{c['iso3']}: no output (exit {r.returncode}) {r.stderr.strip()[-200:]}", flush=True)
        return c, r.returncode

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        done = list(pool.map(run, cands))
    merge_shared(done)
    record(done)
    ok = [c for c, rc in done if rc == 0]
    print(f"\n{len(ok)} of {len(done)} onboarded; results/metrics.json and langs.json updated")

    def report(c: dict) -> dict:
        try:
            return json.load(open(REPORTS / f"{c['iso3']}.json", encoding="utf-8"))
        except Exception:
            return {}

    print(f"{'iso':<6}{'language':<24}{'rows':>8}{'g2p':>7}{'PER':>6}{'p2g':>7}{'CER':>6}")
    for c, rc in sorted(done, key=lambda x: -(report(x[0]).get("merge") or {}).get("rows", 0)):
        rep = report(c)
        if rc:
            why = rep.get("failed") or rep.get("skipped") or "download or merge failed"
            print(f"{c['iso3']:<6}{c['name'][:23]:<24}  FAILED: {why}")
            continue
        g = (rep.get("bench") or {}).get("g2p") or {}
        p = (rep.get("bench") or {}).get("p2g") or {}
        print(f"{c['iso3']:<6}{c['name'][:23]:<24}{(rep.get('merge') or {}).get('rows', 0):>8,}"
              f"{g.get('exact', float('nan')):>7.1f}{g.get('per', float('nan')):>6.1f}"
              f"{p.get('exact', float('nan')):>7.1f}{p.get('cer', float('nan')):>6.1f}")
    return 0 if all(rc == 0 for _c, rc in done) else 1


if __name__ == "__main__":
    raise SystemExit(main())
