#!/usr/bin/env python3
"""Merge the staged sources of a language into one lexicon: merged.tsv.

Inputs, in staging/<lang>/ (any may be missing):
  manual.tsv          word\tph1 ph2 ...   curated corrections and fills; wins
                      over everything. A row with no pronunciation drops the
                      word (a scrape row that cannot be repaired).
  gruut.tsv           word\tph1 ph2 ...   gruut lexicon (segmented, stress-marked);
                      gruut.folded.tsv, gruut after a fold script, is preferred when present
  wikipron.tsv        word\tpʰ1 pʰ2 ...  (broad phonemic, spaced)
  wikipron.folded.tsv the scrape after a fold script (scripts/fold_mandarin.py);
                      preferred over wikipron.tsv
  wikipron-*.tsv      script or dialect sidecars (e.g. wikipron-cyrl.tsv beside
                      the Latin hbs file); union in behind the primary file
  kaikki.tsv          Wiktionary extraction, same upstream as WikiPron, keeping
                      inflected forms; kaikki.folded.tsv is preferred when present
  voxcommunis.tsv     forced alignments of Common Voice; voxcommunis.folded.tsv
                      (scripts/fold_tswana.py) is preferred when present
  unihan.tsv, cedict.tsv, cccanto.tsv   systematic Chinese readings (scripts/build_chinese_readings.py)
  *.in-gruut.tsv     a fill already converted into gruut's notation (named for
                      where it came from: wikipron, kaikki); used only behind a
                      gruut-primary lexicon
  *.in-kaikki.tsv    the same behind a Wiktionary-primary lexicon: gruut's and
                      WikiPron's rows converted into Wiktionary's notation by
                      scripts/build_english_accents.py. Such a file also makes
                      Wiktionary the primary, as an in-gruut fill makes gruut
  cv-fill.tsv         Common Voice alignments (scripts/fold_latvian_cvfill.py), a
                      fill behind a lexicon whose primary source is Wiktionary's
  kept.tsv            rows of the lexicon that no source beside it yields any
                      more, kept when the sources were harvested again; a source
                      row always wins over a kept one

Output: staging/<lang>/merged.tsv and merge-strategy.txt; with the
variants strategy also variants.tsv.

Rules:
- manual.tsv rows win on word conflicts (hand-verified corrections and
  fills — e.g. the Icelandic number words the scrape missed; see
  staging/isl/manual.tsv and issue #5).
- gruut rows win on word conflicts (consistent segmentation + stress is
  what the voices expect).
- --strategy union: WikiPron fills words gruut lacks. WARNING: the two
  sources use conflicting IPA conventions (stress marks, diacritics);
  union is only safe once a normaliser exists — measured on German it
  dropped P2G exact from 50% (gruut-only) to 16% (union).
- --strategy gruut-only (default when gruut exists): keep gruut alone,
  but for a wikipron.in-gruut.tsv fill, which is in gruut's notation.
- --strategy wikipron-only: keep wikipron alone (for comparison rows).
- --strategy kaikki-only: keep kaikki alone (what the automatic rule
  picks when kaikki is the only source); voxcommunis-only likewise.
- --strategy variants: merged.tsv follows the auto rule (bigger source
  wins), and a variants.tsv sidecar records every non-identical row of
  the OTHER source (real dialect variants + convention-clashed
  duplicates + words the primary lacks) so the variant-preserving
  lexicon and ranked-candidates API can use them without poisoning
  the primary training data.
- Fills. kaikki.tsv, unihan.tsv, cedict.tsv and cccanto.tsv only add
  words the lexicon lacks: they never replace a gruut, wikipron or manual
  row, and they are used only behind a lexicon whose primary source is a
  wikipron file (kaikki is the same upstream; the Chinese readings are
  converted into that lexicon's own notation and measured against it).
  --without-fills leaves them all out.
- Both files normalised to NFC; word keys casefolded for Latin scripts.
- A key with whitespace in it is dropped from every source, manual and
  fills included. Consumers look words up one token at a time, so a
  multi-word key can never be reached (2026-12-25: 29,940 such rows in
  12 lexicons, 22,035 of them Vietnamese). The count is written to
  merge-strategy.txt.
"""

from __future__ import annotations

import argparse
import unicodedata
from collections.abc import Sequence
from pathlib import Path

# sources that only fill, in the order they are applied
FILLS = ("kaikki", "unihan", "cedict", "cccanto")
# fills in the lexicon's own notation that may follow any Wiktionary source
WIKTIONARY_FILLS = ("cv-fill",)


# multi-word keys load() dropped, by source file: str(path) -> rows
_PHRASE_KEYS: dict[str, int] = {}


def load(path: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        word, _, pron = line.partition("\t")
        word = word.strip()
        pron = unicodedata.normalize("NFC", pron.strip())
        if not word or not pron:
            continue
        if any(ch.isspace() for ch in word):
            _PHRASE_KEYS[str(path)] = _PHRASE_KEYS.get(str(path), 0) + 1
            continue
        w = word.lower() if word.isascii() else unicodedata.normalize("NFC", word)
        rows.setdefault(w, pron)
    return rows


def _key(word: str) -> str:
    return word.lower() if word.isascii() else unicodedata.normalize("NFC", word)


def manual_drops(d: Path) -> set[str]:
    """Words whose manual.tsv row has no pronunciation."""
    out: set[str] = set()
    if not (d / "manual.tsv").exists():
        return out
    for line in (d / "manual.tsv").read_text(encoding="utf-8").splitlines():
        word, _, pron = line.partition("\t")
        if word.strip() and not pron.strip():
            out.add(_key(word.strip()))
    return out


def load_sources(d: Path) -> tuple[dict[str, dict[str, str]], bool]:
    """Every source merge knows about, by name: manual, gruut, wiki, and
    one per name in FILLS; and whether wikipron.folded.tsv supplied the
    wikipron rows."""
    manual = load(d / "manual.tsv")
    gruut = load(d / "gruut.folded.tsv") or load(d / "gruut.tsv")
    folded = load(d / "wikipron.folded.tsv")
    wiki = folded or load(d / "wikipron.tsv")
    # script/dialect sidecars (e.g. wikipron-cyrl.tsv beside the Latin
    # hbs file): union in; the primary file wins on key overlap.
    for side in sorted(d.glob("wikipron-*.tsv")):
        for w, p in load(side).items():
            wiki.setdefault(w, p)
    kaikki = load(d / "kaikki.folded.tsv") or load(d / "kaikki.tsv")
    vox = load(d / "voxcommunis.folded.tsv") or load(d / "voxcommunis.tsv")
    out = {"manual": manual, "gruut": gruut, "wiki": wiki, "kaikki": kaikki, "voxcommunis": vox,
           "kept": load(d / "kept.tsv")}
    for name in (*FILLS[1:], *WIKTIONARY_FILLS):
        out[name] = load(d / f"{name}.tsv")
    # several files may be in gruut's notation; the earliest name wins a word
    in_gruut: dict[str, str] = {}
    for f in sorted(d.glob("*.in-gruut.tsv")):
        for w, p in load(f).items():
            in_gruut.setdefault(w, p)
    out["in-gruut"] = in_gruut
    # the same in Wiktionary's notation, behind a Wiktionary-primary lexicon
    in_kaikki: dict[str, str] = {}
    for f in sorted(d.glob("*.in-kaikki.tsv")):
        for w, p in load(f).items():
            in_kaikki.setdefault(w, p)
    out["in-kaikki"] = in_kaikki
    return out, bool(folded)


def assemble(d: Path, strategy: str = "auto", fills: Sequence[str] = FILLS) -> tuple[dict[str, str], dict[str, object]]:
    """The merged lexicon of staging folder d, and what went into it:
    strategy, note, counts, and `variants` (word, pronunciation, kind)
    for the variants strategy. Nothing is written."""
    _PHRASE_KEYS.clear()
    src, wiki_folded = load_sources(d)
    phrases = sum(_PHRASE_KEYS.values())
    manual, gruut, wiki, kaikki = src["manual"], src["gruut"], src["wiki"], src["kaikki"]

    if strategy == "auto":
        if gruut and not wiki:
            strategy = "gruut-only"
        elif not wiki and kaikki and not gruut:
            strategy = "kaikki-only"
        elif kaikki and not gruut and src["in-kaikki"]:
            # rows of other sources converted into Wiktionary's notation:
            # Wiktionary is the primary, as gruut is behind an in-gruut fill
            strategy = "kaikki-only"
        elif not wiki and not kaikki and not gruut and src["voxcommunis"]:
            strategy = "voxcommunis-only"
        else:
            strategy = "gruut-only" if len(gruut) >= len(wiki) else "wikipron-only"

    counts: dict[str, int] = {"new": 0}
    variants: list[tuple[str, str, str]] = []
    primary_is_gruut = len(gruut) >= len(wiki)
    note = strategy
    if strategy == "variants":
        # primary follows the auto rule (bigger source keeps merged.tsv);
        # the sidecar preserves the OTHER source's non-identical rows.
        if primary_is_gruut:
            source, source_name, other, other_name = gruut, "gruut", wiki, "wikipron"
        else:
            source, source_name, other, other_name = wiki, "wikipron", gruut, "gruut"
        src_cf = {k.casefold(): v for k, v in source.items()}
        n_clash = n_oov = 0
        for w in sorted(other):
            cf = w.casefold()
            if cf in src_cf:
                if other[w] != src_cf[cf]:
                    variants.append((w, other[w], "clash"))
                    n_clash += 1
            else:
                variants.append((w, other[w], "oov"))
                n_oov += 1
        note = (f"primary {source_name}; variants {n_clash + n_oov} "
                f"({n_clash} clashes, {n_oov} primary-OOV) from {other_name}")
    elif strategy == "gruut-only":
        source, source_name = gruut, "gruut"
    elif strategy == "wikipron-only":
        source, source_name = wiki, "wikipron"
    elif strategy == "kaikki-only":
        source, source_name = kaikki, "kaikki"
    elif strategy == "voxcommunis-only":
        source, source_name = src["voxcommunis"], "voxcommunis"
    else:
        source, source_name = dict(gruut), "union(gruut+wikipron)"
        for w, p in wiki.items():
            if w not in source:
                source[w] = p
                counts["new"] += 1

    merged = dict(source)
    dropped = manual_drops(d)
    for w, p in manual.items():
        if merged.get(w) != p:
            merged[w] = p
            counts["manual"] = counts.get("manual", 0) + 1
    if strategy == "wikipron-only" or (strategy == "variants" and not primary_is_gruut):
        for name in fills:                       # each fills only what is still missing
            for w, p in src[name].items():
                if w not in merged and w not in dropped:
                    merged[w] = p
                    counts[name] = counts.get(name, 0) + 1
    if strategy in ("wikipron-only", "kaikki-only") or (strategy == "variants" and not primary_is_gruut):
        for name in WIKTIONARY_FILLS:
            for w, p in src[name].items():
                if w not in merged and w not in dropped:
                    merged[w] = p
                    counts[name] = counts.get(name, 0) + 1
    for w, p in src["kept"].items():
        if w not in merged and w not in dropped:
            merged[w] = p
            counts["kept"] = counts.get("kept", 0) + 1
    if strategy == "kaikki-only":
        for w, p in src["in-kaikki"].items():          # already in Wiktionary's notation
            if w not in merged and w not in dropped:
                merged[w] = p
                counts["in-kaikki"] = counts.get("in-kaikki", 0) + 1
    if strategy == "gruut-only" or (strategy == "variants" and primary_is_gruut):
        for w, p in src["in-gruut"].items():          # already in gruut's notation
            if w not in merged and w not in dropped:
                merged[w] = p
                counts["in-gruut"] = counts.get("in-gruut", 0) + 1
    for w in dropped:
        if merged.pop(w, None) is not None:
            counts["dropped"] = counts.get("dropped", 0) + 1

    if phrases:
        counts["phrase_keys"] = phrases
        note += f"; phrase keys dropped: {phrases:,}"
    if wiki_folded:
        note += " + mandarin fold (scripts/fold_mandarin.py)"
    systematic = [f"{name} {counts[name]}" for name in (*fills, *WIKTIONARY_FILLS, "in-gruut", "in-kaikki", "kept")
                  if name != "kaikki" and counts.get(name)]
    if systematic:
        note += "; fills: " + ", ".join(systematic)
    report: dict[str, object] = {
        "strategy": strategy, "note": note, "counts": counts, "variants": variants,
        "sources": {"gruut": len(gruut), "wikipron": len(wiki), "kaikki": len(kaikki), "manual": len(manual)},
    }
    return merged, report


def base_lexicon(d: Path) -> dict[str, str]:
    """merged.tsv as it would be without the systematic Chinese readings:
    what build_chinese_readings.py measures new readings against, so that
    a second run of that build starts from the same lexicon."""
    return assemble(d, fills=("kaikki",))[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("lang")
    ap.add_argument("--staging", default="staging")
    ap.add_argument("--strategy", choices=["auto", "union", "gruut-only",
                    "wikipron-only", "kaikki-only", "voxcommunis-only", "variants"], default="auto",
                    help="auto = gruut-only when gruut exists, else wikipron-only")
    ap.add_argument("--without-fills", action="store_true",
                    help="leave out every fill (kaikki, unihan, cedict, cccanto): for a lexicon made before "
                         "a fill file was placed beside it and never merged")
    args = ap.parse_args()

    d = Path(args.staging) / args.lang
    merged, report = assemble(d, args.strategy, fills=() if args.without_fills else FILLS)
    counts, strategy = report["counts"], report["strategy"]

    with (d / "merged.tsv").open("w", encoding="utf-8") as f:
        for w in sorted(merged):
            f.write(f"{w}\t{merged[w]}\n")
    if strategy == "variants":
        with (d / "variants.tsv").open("w", encoding="utf-8") as vf:
            for w, pron, _kind in report["variants"]:
                vf.write(f"{w}\t{pron}\n")

    if counts.get("manual"):
        print(f"  manual.tsv: {counts['manual']} entries applied (overrides + fills)")
    if counts.get("dropped"):
        print(f"  manual.tsv: {counts['dropped']} words dropped")
    if counts.get("phrase_keys"):
        print(f"  multi-word keys dropped: {counts['phrase_keys']} rows (no per-token lookup reaches them)")
    for name in FILLS:
        if counts.get(name):
            print(f"  {name}.tsv: {counts[name]} words filled in")
    extra = f"; {report['note']}" if strategy == "variants" else ""
    print(
        f"{args.lang}: gruut {report['sources']['gruut']} + wikipron {report['sources']['wikipron']} "
        f"[{strategy}, +{counts['new']} new] -> {len(merged)} in {d / 'merged.tsv'}{extra}"
    )
    (d / "merge-strategy.txt").write_text(report["note"] + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
