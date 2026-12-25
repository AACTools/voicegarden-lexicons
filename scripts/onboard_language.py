#!/usr/bin/env python3
"""Bring one Wiktionary language into the archive: harvest, merge, validate, benchmark.

For a language that has no dictionary here yet and has a Wiktionary
dictionary (the coverage ledger's "harvestable" tier,
docs/coverage-ledger.md).

  scripts/onboard_language.py --name Macedonian --iso mkd
  scripts/onboard_batch.py --candidates candidates.json   (many at once)

Stages, each idempotent (pass --force to redo):

  1. harvest   kaikki.org's JSONL -> staging/<iso>/kaikki.tsv
     The first IPA given for a word. Stress marks are KEPT, each as its
     own token before the stressed syllable. (harvest_kaikki.py drops
     them to match the WikiPron-broad wave; for a language whose stress
     is not shown in the spelling that discards what a TTS needs.)
     Brackets, slashes and syllable breaks go. A word may contain
     letters, combining marks, a hyphen, an apostrophe or a middle dot:
     nothing else. Capitalised proper nouns stay, as in the other
     Wiktionary-sourced languages.
  2. fold      none. Wiktionary's notation is kept: with Wiktionary as
     the only source it is the language's own convention, and a fold has
     a purpose only when there is a real voice to match. --inventory
     TOKENS_FILE checks the symbols against a voice's inventory and
     reports what that voice cannot say.
  3. merge     merge_sources.py (kaikki-only) -> merged.tsv, merge-strategy.txt
  4. validate  rows, symbols, rare symbols, scripts, stress, homographs.
     Fails below --min-rows (500, the ledger's threshold).
  5. bench     floravox-train-phonetisaurus, both directions, with the
     trainer's holdout metrics: the same artefacts as bench_lang.sh
     (wf-g2p.fst, wf-p2g.fst, *.train.log, *.train.log.json). Results
     are written per language here; onboard_batch.py merges them into
     results/metrics.json afterwards, because that file is shared.

Nothing is committed. The report is runs-onboard/reports/<iso>.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import harvest_kaikki as hk  # noqa: E402  (segment: the corpus's token segmentation)

RUNS = REPO / "runs-onboard"
DUMPS = RUNS / "dumps"
REPORTS = RUNS / "reports"
LICENSE = ("kaikki.org extraction of the English Wiktionary\n"
           "https://kaikki.org/dictionary/ — CC BY-SA 4.0,\n"
           "(c) Wiktionary contributors. Same grant as the WikiPron scrape\n"
           "(WikiPron is a filtered scrape of the same source).\n")
BREAKS = re.compile(r"[/\[\].|‖]")      # brackets, slashes, syllable breaks; the stress marks ˈ ˌ stay
PARENS = re.compile(r"[()]")
KEEP_CHARS = set("-’'ʼ·")               # hyphen, apostrophes, the middle dot
STRESS = set("ˈˌ")
JUNK = set("…⁓‿-–—~")


def download(name: str) -> dict:
    """kaikki.org's JSONL for the language, kept under runs-onboard/dumps.
    The link is taken from the language's dictionary page: the file name
    drops spaces and hyphens from the name (West Circassian ->
    WestCircassian), which is not safe to guess."""
    DUMPS.mkdir(parents=True, exist_ok=True)
    path = DUMPS / f"{name}.jsonl"
    if not (path.exists() and path.stat().st_size > 0):
        page = f"https://kaikki.org/dictionary/{urllib.parse.quote(name)}/index.html"
        req = urllib.request.Request(page, headers={"User-Agent": "voicegarden-lexicons (onboarding)"})
        with urllib.request.urlopen(req, timeout=120) as r:
            html = r.read().decode("utf-8", "replace")
        m = re.search(r'href="([^"]+\.jsonl)"', html)
        if not m:
            raise SystemExit(f"{name}: no raw-data link on {page}")
        url = urllib.parse.urljoin(page, m.group(1))
        part = path.with_suffix(".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "voicegarden-lexicons (onboarding)"}), timeout=180) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        with open(part, encoding="utf-8") as f:
            json.loads(f.readline())      # it has to be JSONL
        part.rename(path)
    return {"file": str(path.relative_to(REPO)), "bytes": path.stat().st_size}


def word_ok(w: str) -> bool:
    return bool(w) and all(unicodedata.category(c)[0] in "LM" or c in KEEP_CHARS for c in w)


def normalise(ipa: str) -> str:
    ipa = unicodedata.normalize("NFC", ipa).split(",")[0]
    ipa = PARENS.sub("", BREAKS.sub(" ", ipa))
    out: list[str] = []
    for tok in ipa.split():
        # filter after segmentation: the tokenizer splits a link mark (‿)
        # off its neighbours, so it only becomes its own token afterwards
        out.extend(u for u in hk.segment(tok).split() if u not in JUNK)
    return " ".join(out)


BARE_WORD = re.compile(r"\(?[A-Za-z]{4,}\)?")


def first_ipa(entry: dict) -> str | None:
    """The first pronunciation Wiktionary gives, skipping fields that are
    not one: a template now and then leaks a label into them, as
    '(singular' for Classical Syriac ܠܓܝܘܢܐ, ahead of the real readings.
    The segmenter would take such a word apart into its letters, one
    "phone" each. A bare Latin word of four letters or more, with or
    without a stray bracket, is never IPA."""
    for sound in entry.get("sounds") or []:
        ipa = sound.get("ipa")
        if ipa and not BARE_WORD.fullmatch(ipa.strip()):
            return ipa
    return None


def harvest(dump: Path, iso: str) -> dict:
    rows: dict[str, str] = {}
    dropped: Counter[str] = Counter()
    entries = with_ipa = homographs = 0
    with dump.open(encoding="utf-8") as f:
        for line in f:
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                dropped["unparseable line"] += 1
                continue
            entries += 1
            ipa = first_ipa(e)
            if not ipa:
                dropped["no IPA"] += 1
                continue
            with_ipa += 1
            w = unicodedata.normalize("NFC", str(e.get("word") or "").strip())
            if not word_ok(w):
                dropped["word has spaces, digits or symbols"] += 1
                continue
            pron = normalise(ipa)
            if not pron:
                dropped["nothing left of the pronunciation"] += 1
                continue
            if w in rows:
                dropped["repeat word"] += 1
                homographs += rows[w] != pron
                continue
            rows[w] = pron
    d = REPO / "staging" / iso
    d.mkdir(parents=True, exist_ok=True)
    (d / "kaikki.tsv").write_text("".join(f"{w}\t{p}\n" for w, p in rows.items()), encoding="utf-8")
    (d / "LICENSE.kaikki").write_text(LICENSE, encoding="utf-8")
    return {"entries": entries, "with_ipa": with_ipa, "rows": len(rows),
            "repeat words with a different pronunciation": homographs, "dropped": dict(dropped)}


def script_of(word: str) -> str:
    for c in word:
        if unicodedata.category(c).startswith("L"):
            return unicodedata.name(c, "?").split()[0]
    return "none"


def validate(tsv: Path, min_rows: int, inventory: Path | None) -> dict:
    rows = [line.rstrip("\n").split("\t") for line in tsv.open(encoding="utf-8")]
    toks: Counter[str] = Counter(t for _w, p in rows for t in p.split())
    scripts: Counter[str] = Counter(script_of(w) for w, _p in rows)
    res = {
        "rows": len(rows),
        "symbols": len(toks),
        "stress_marked_rows": sum(1 for _w, p in rows if STRESS & set(p.split())),
        "scripts": dict(scripts.most_common(4)),
        "rare_symbols": sorted(t for t, c in toks.items() if c <= 3),
        "odd_symbols": sorted(t for t in toks if any(unicodedata.category(c)[0] in "PSZC" and c not in STRESS for c in t)),
        "ok": len(rows) >= min_rows and not any(len(w) > 40 for w, _p in rows),
    }
    if inventory:
        inv = {l.split()[0] for l in inventory.read_text(encoding="utf-8").splitlines() if l.strip()}
        res["not_in_inventory"] = sorted((t for t in toks if t not in inv), key=lambda t: -toks[t])
        res["rows_the_inventory_cannot_say"] = sum(1 for _w, p in rows if any(t not in inv for t in p.split()))
    return res


def merge(iso: str, name: str) -> dict:
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "merge_sources.py"), iso,
                        "--staging", str(REPO / "staging")], capture_output=True, text=True)
    merged = REPO / "staging" / iso / "merged.tsv"
    if r.returncode or not merged.exists():
        return {"error": (r.stdout + r.stderr)[-300:]}
    rows = sum(1 for _ in merged.open(encoding="utf-8"))
    dropped = re.search(r"multi-word keys dropped: (\d+) rows", r.stdout)
    phrased = f" Multi-word keys dropped: {int(dropped.group(1)):,}." if dropped else ""
    (REPO / "staging" / iso / "merge-strategy.txt").write_text(
        f"kaikki-only: Wiktionary's own notation, stress kept. Harvested {dt.date.today().isoformat()} "
        f"by scripts/onboard_language.py from kaikki.org-dictionary-{name}.jsonl. "
        f"No fold: no audited target voice for this language.{phrased}\n", encoding="utf-8")
    return {"rows": rows, "log": r.stdout.strip()[-200:]}


def bench(iso: str) -> dict:
    train = shutil.which("floravox-train-phonetisaurus") or str(Path.home() / "GitHub/AACTools/floravox/target/debug/floravox-train-phonetisaurus")
    if not os.access(train, os.X_OK):
        return {"skipped": "floravox-train-phonetisaurus not found"}
    d = REPO / "staging" / iso
    res: dict[str, object] = {}
    for direction, extra, pattern, keys in (
            ("g2p", [], r"eval: exact ([\d.]+)%, PER ([\d.]+)%, coverage ([\d.]+)%", ("exact", "per", "coverage")),
            ("p2g", ["--reverse"], r"eval \(p2g\): exact ([\d.]+)%, CER ([\d.]+)%, coverage ([\d.]+)%", ("exact", "cer", "coverage"))):
        fst, log = d / f"wf-{direction}.fst", d / f"{direction}.train.log"
        r = subprocess.run([train, *extra, str(d / "merged.tsv"), str(fst)], capture_output=True, text=True)
        text = r.stdout + r.stderr
        log.write_text(text, encoding="utf-8")
        m = re.search(pattern, text)
        if r.returncode or not m:
            res[direction] = {"error": text.strip()[-200:]}
            fst.unlink(missing_ok=True)
            continue
        row = {k: float(v) for k, v in zip(keys, m.groups())}
        (d / f"{direction}.train.log.json").write_text(json.dumps(row), encoding="utf-8")
        res[direction] = row
    return res


def onboard(name: str, iso: str, args: argparse.Namespace) -> tuple[int, dict]:
    d = REPO / "staging" / iso
    if (d / "merged.tsv").exists() and (d / "wf-p2g.fst").exists() and not args.force:
        return 0, {"iso": iso, "name": name, "skipped": "already onboarded (pass --force to redo)"}
    report: dict[str, object] = {"iso": iso, "name": name, "date": dt.date.today().isoformat()}
    created = not d.exists()
    if args.force or not (d / "kaikki.tsv").exists():
        report["dump"] = download(name)
        report["harvest"] = harvest(DUMPS / f"{name}.jsonl", iso)
        created = True
    elif (REPORTS / f"{iso}.json").exists():
        # the lexicon is already there (a language left thin last time):
        # keep what that run counted
        try:
            previous = json.loads((REPORTS / f"{iso}.json").read_text(encoding="utf-8"))
            report["harvest"] = previous.get("harvest")
            report["dump"] = previous.get("dump")
        except (OSError, json.JSONDecodeError):
            pass
    report["validate"] = validate(d / "kaikki.tsv", args.min_rows, args.inventory)
    if not report["validate"]["ok"]:
        report["failed"] = f"fewer than {args.min_rows} usable rows" if report["validate"]["rows"] < args.min_rows else "a word over 40 characters"
        if created:
            shutil.rmtree(d, ignore_errors=True)   # too thin to keep: leave no folder behind
        return 1, report
    report["merge"] = merge(iso, name)
    if "error" in report["merge"]:
        return 1, report
    if not args.skip_bench:
        report["bench"] = bench(iso)
    return 0, report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="the language's name on kaikki.org (e.g. Macedonian)")
    ap.add_argument("--iso", required=True, help="staging folder / ISO 639-3 (e.g. mkd)")
    ap.add_argument("--min-rows", type=int, default=500)
    ap.add_argument("--inventory", type=Path, help="a voice's tokens.txt: check the symbols against it")
    ap.add_argument("--skip-bench", action="store_true")
    ap.add_argument("--force", action="store_true", help="harvest and benchmark again")
    args = ap.parse_args()
    iso = args.iso.strip()
    if not re.fullmatch(r"[a-z]{3}(-[A-Za-z]{2,4})?", iso):
        print(f"--iso must look like a staging folder name (aar, spa-LatAm): {iso!r}")
        return 2
    rc, report = onboard(args.name, iso, args)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{iso}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    v, b = report.get("validate", {}), report.get("bench", {})
    if "merge" not in report:                 # skipped, or failed before the merge
        print(f"{iso} {args.name}: {report.get('skipped') or report.get('failed') or 'did not get as far as merging'}")
        return rc
    if rc:
        print(f"{iso} {args.name}: FAILED, {report.get('failed') or report.get('merge', {}).get('error') or report.get('skipped')}")
    else:
        g, p = b.get("g2p", {}), b.get("p2g", {})
        print(f"{iso} {args.name}: {report['merge']['rows']:,} rows, {v['symbols']} symbols, "
              f"{v['stress_marked_rows'] / v['rows']:.0%} stress-marked | holdout g2p exact "
              f"{g.get('exact', float('nan')):.1f}% PER {g.get('per', float('nan')):.1f}% | p2g exact "
              f"{p.get('exact', float('nan')):.1f}% CER {p.get('cer', float('nan')):.1f}%")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
