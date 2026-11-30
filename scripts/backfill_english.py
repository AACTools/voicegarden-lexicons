#!/usr/bin/env python3
"""Backfill the lookup tier of the two great English lexicons where two
independent methods agree.

  python3 scripts/backfill_english.py             # write the files
  python3 scripts/backfill_english.py --check    # do the committed files still come out the same?
  python3 scripts/backfill_english.py --report   # measure, write nothing

Why
  The British lexicon (staging/eng-UK) covers 78% of the 20,000 most
  frequent English words; the American one 97%. What it lacks is mostly
  inflections, for which Wiktionary gives no IPA, and words Wiktionary
  records only in American pronunciation. The models fill such gaps at run
  time; for looking a word up in a bundle, a row is worth having.

How
  For a word the British lexicon lacks and the American one has, the
  American row is converted by the regular correspondences between the
  accents (scripts below: oʊ is əʊ, an r after a vowel goes and the vowel
  pays, LOT and BATH by the spelling). On its own that is right in 75% of
  the attested words. espeak-ng's Received Pronunciation voice is right in
  43%. Where the two agree exactly, they are right in 93%: the agreement is
  the test. Only such rows are kept.

  Each run measures that precision again, on the words attested in both
  accents, and refuses to write if it falls under MIN_PRECISION.

Licence
  espeak-ng is GPLv3. Here it is a checker: every row kept is the American
  row converted, in the notation of the lexicon; espeak's own string is
  compared with it and discarded. Nothing of espeak's data is copied out.
  The rows are Wiktionary's and gruut's (en-US, from CMUdict), converted:
  CC BY-SA 4.0 and MIT, as the lexicon they stand beside.

Where they go
  staging/eng-UK/backfill.tsv and staging/eng-US/backfill.tsv, behind the
  lexicon in their bundles (build.py: extra_paths). They are never merged
  into merged.tsv, which the training corpus is built from: generated rows
  do not train the models.
"""
from __future__ import annotations

import argparse
import difflib
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import build_english_accents as b  # noqa: E402

UK, US = b.ACCENTS["eng-UK"], b.ACCENTS["eng-US"]
PHONEMES = {"uk": b.UK_PHONEMES, "us": b.US_PHONEMES}
ESPEAK = {"uk": "en-gb-x-rp", "us": "en-us"}
OUT = {"uk": "eng-UK", "us": "eng-US"}
MIN_PRECISION = 0.90
VOWELS = b.VOWELS                                       # the lexicon's own notion of a vowel
BATH_AFTER = re.compile(r"(ss|st|sk|sp|ft|th|nth|nce|nch|sl|sm|dvan|af|ath)")
# words spelled like BATH words that are not: the vowel is æ in both accents
NOT_BATH = set("gas lass ass bass mass brass ant rant pant scant sand hand band stand land grand blank camp "
               "tamp stamp tact fact exact act tract compact contact fantasy athlete anchor banter cant".split())
CLOTH_AFTER = re.compile(r"(ff|ss|st|th)")


def is_vowel(t: str) -> bool:
    return bool(t) and t[0] in VOWELS


def convert(tokens: list[str], word: str, to: str) -> list[str]:
    """the row of one accent as the other accent says it, by the regular
    correspondences. Where the spelling decides (LOT or PALM, BATH, CLOTH)
    it is followed; a vowel group that does not line up with one of the
    spelling's is converted without that help."""
    # a silent e at the end, or before a final d or s (place, advanced, sauces), is not a vowel group
    stripped = re.sub(r"([aiouy]?[^aeiouy])e(?=(d|s)?$)", r"\1", word)
    spoken = stripped if len(re.findall(r"[aeiouy]+", stripped)) == len(re.findall(r"[aeiouy]+", word)) - 1 else word
    letters = [(m.start(), m.end()) for m in re.finditer(r"[aeiouy]+", spoken)]
    runs, start = [], None
    for i, t in enumerate(tokens + ["#"]):
        if is_vowel(t) and start is None:
            start = i
        elif not is_vowel(t) and start is not None:
            runs.append((start, i)); start = None
    # what follows a vowel group is read in the whole word: dance keeps its nce
    aligned = [(s, e, spoken[a:c], word[c:c + 1] == "r", word[c:c + 6]) for (s, e), (a, c) in zip(runs, letters)] \
        if len(letters) == len(runs) else []
    out: list[str] = []
    drop_r = False
    g = i = 0
    while i < len(tokens):
        t = tokens[i]
        if aligned and g < len(aligned) and i == aligned[g][0]:
            s, e, lt, r_after, after = aligned[g]; g += 1
        elif is_vowel(t) and (i == 0 or not is_vowel(tokens[i - 1])):
            s, lt, r_after, after = i, "", False, ""
            e = i
            while e < len(tokens) and (is_vowel(tokens[e]) or tokens[e] == "ˈ"):
                e += 1
        else:
            if t == "ˈ":
                i += 1; continue
            if drop_r and t == "ɹ":
                drop_r = False; i += 1; continue
            drop_r = False
            if to == "us" and t == "j" and out and out[-1] in ("n", "d", "t", "s", "z", "l", "θ", "d͡ʒ", "t͡ʃ"):
                i += 1; continue                                   # American drops the yod after an alveolar
            out.append(t); i += 1; continue
        run = [x for x in tokens[s:e] if is_vowel(x)]
        stressed = s > 0 and tokens[s - 1] == "ˈ"
        nxt = next((x for x in tokens[e:] if x != "ˈ"), "#")
        nxt2 = next((x for x in tokens[e + 1:] if x != "ˈ"), "#") if nxt == "ɹ" else "#"
        trailing = sum(1 for x in tokens[e:] if not is_vowel(x) and x != "ˈ" and x != "ɹ")
        known = bool(lt)
        new: list[str]
        if to == "uk":
            if "ɚ" in run:
                k = run.index("ɚ"); before = run[:k]
                if run == ["ɚ"] and stressed and not is_vowel(nxt):
                    new = ["ɜː"]                                      # a stressed NURSE vowel
                else:
                    new = ([before[-1] + "ː"] + before[:-1]) if before and before[-1] in ("ɑ", "ɔ") else before
                    new += ["ə", "ɹ"] if (r_after and is_vowel(nxt)) else ["ə"]
            elif nxt == "ɹ" and is_vowel(nxt2):                       # a linking r stays
                new = {"ɛ": ["ə"], "i": ["ɪ"], "u": ["ʊ"], "ɑ": ["ɑː"], "ɔ": ["ɔː"]}.get("".join(run), run)
            elif nxt == "ɹ" and (r_after or not known):               # non-rhotic: the r goes, the vowel pays
                new = {"ɑ": ["ɑː"], "ɔ": ["ɔː"], "ɛ": ["ɛ", "ə"], "ɪ": ["ɪ", "ə"], "ʊ": ["ʊ", "ə"], "i": ["ɪ", "ə"],
                       "u": ["ʊ", "ə"], "eɪ": ["eɪə"], "aɪ": ["aɪə"], "aʊ": ["aʊə"]}.get("".join(run), run + ["ə"])
                drop_r = True
            else:
                new = []
                for k, x in enumerate(run):
                    if x == "o" and k + 1 < len(run) and run[k + 1] == "ʊ":
                        new.append("ə")                              # GOAT
                    elif x == "ɑ":
                        new.append("ɒ" if (not known or ("o" in lt and not lt.startswith("a"))) else "ɑː")   # LOT or PALM
                    elif x == "ɔ" and len(run) == 1:
                        new.append("ɒ" if (known and lt == "o" and CLOTH_AFTER.match(after)) else "ɔː")   # CLOTH or THOUGHT
                    elif x == "æ" and known and lt.startswith("a") and (BATH_AFTER.match(after) or re.search(r"(alf|alm)$", word)) \
                            and word not in NOT_BATH:
                        new.append("ɑː")                             # BATH
                    elif x == "i" and not (not stressed and trailing <= 1):
                        new.append("iː")                             # FLEECE, the happy vowel aside
                    elif x == "u":
                        new.append("uː")
                    else:
                        new.append(x)
        else:
            said = "".join(run)
            if said in ("əʊ", "əu"):
                new = ["o", "ʊ"]
            elif said == "ɒ":
                new = ["ɑ"]
            elif said == "ɪ" and not stressed and is_vowel(nxt):
                new = ["i"]                                          # happy-tensing
            elif r_after or (not known and nxt == "ɹ"):
                base = {"ɑː": ["ɑ"], "ɔː": ["ɔ"], "ɔ": ["ɔ"], "ɜː": [], "ə": [], "ɛə": ["ɛ"], "ɪə": ["ɪ"], "ʊə": ["ʊ"],
                        "aʊə": ["a", "ʊ"], "ɑ": ["ɑ"], "ɪ": ["ɪ"], "ɛ": ["ɛ"], "ʊ": ["ʊ"], "ʌ": ["ʌ"], "eɪ": ["eɪ"],
                        "aɪ": ["aɪ"], "aʊ": ["aʊ"], "ɔɪ": ["ɔɪ"], "iː": ["i"], "uː": ["u"]}.get(said, run)
                new = base if nxt == "ɹ" else (["ɚ"] if said in ("ɜː", "ə") else base + ["ɹ"])
            else:
                new = {"iː": ["i"], "uː": ["u"], "ɔː": ["ɔ"], "ɜː": ["ɚ"]}.get(said, run)
                if said == "ɑː":
                    new = ["æ"] if known and lt.startswith("a") and (BATH_AFTER.match(after) or re.search(r"(alf|alm)$", word)) \
                        and word not in NOT_BATH else ["ɑ"]
        if stressed:
            out.append("ˈ")
        out.extend(new)
        i = e
    return out


def espeak(words: list[str], to: str) -> dict[str, list[str]]:
    """espeak-ng's pronunciation of each word, in the lexicon's notation.
    espeak's habits evened out: ɐ for ə, ɪ for the happy vowel at the end
    of a word, and a secondary mark where a function word's only stress is."""
    if not shutil_which("espeak-ng"):
        raise SystemExit("espeak-ng is not installed: apt install espeak-ng")
    work = REPO / "runs-english"
    work.mkdir(exist_ok=True)
    f = work / "backfill-words.txt"
    f.write_text("".join(w + ".\n" for w in words), encoding="utf-8")
    r = subprocess.run(["espeak-ng", "-q", "--ipa", "-v", ESPEAK[to], "-f", str(f)], capture_output=True, text=True)
    lines = [l.strip().rstrip(".") for l in r.stdout.split("\n") if l.strip()]
    if len(lines) != len(words):
        raise SystemExit(f"espeak-ng gave {len(lines)} lines for {len(words)} words")
    out = {}
    for w, line in zip(words, lines):
        s = unicodedata.normalize("NFC", line).replace("ɐ", "ə")
        if "ˈ" not in s:
            s = s.replace("ˌ", "ˈ")
        try:
            row = b.read("/" + s + "/", UK if to == "uk" else US)
        except Exception:
            row = None
        if row and b.clean(row, PHONEMES[to]) and row[-1] == "ɪ":
            row[-1] = "i"
        out[w] = row if row and b.clean(row, PHONEMES[to]) else None
    f.unlink(missing_ok=True)
    return out


def shutil_which(name: str) -> str | None:
    import shutil
    return shutil.which(name)


def measure(src: dict[str, str], tgt: dict[str, str], to: str) -> dict[str, object]:
    """precision of a kept row, on the words attested in both accents: of
    those on which the two methods agree, how many equal the attested row"""
    both = sorted(set(src) & set(tgt))
    es = espeak(both, to)
    n = agreed = right = near = 0
    wrong: list[tuple[str, str, str]] = []
    for w in both:
        row = src[w].split()
        if not b.clean(row, PHONEMES["us" if to == "uk" else "uk"]):
            continue
        c, e = convert(row, w, to), es.get(w)
        if e is None:
            continue
        n += 1
        if c == e:
            agreed += 1
            if c == tgt[w].split():
                right += 1
            else:
                wrong.append((w, " ".join(c), tgt[w]))
    return {"tried": n, "agreed": agreed, "right": right,
            "precision": (right / agreed) if agreed else 0.0, "agreement": (agreed / n) if n else 0.0,
            "wrong": wrong[:40]}


def build(to: str) -> dict[str, object]:
    src_tag, tgt_tag = ("eng-US", "eng-UK") if to == "uk" else ("eng-UK", "eng-US")
    src = b.load_tsv(REPO / "staging" / src_tag / "merged.tsv")
    tgt = b.load_tsv(REPO / "staging" / tgt_tag / "merged.tsv")
    m = measure(src, tgt, to)
    missing = sorted(w for w in src if w not in tgt and b.clean(src[w].split(), PHONEMES["us" if to == "uk" else "uk"]))
    es = espeak(missing, to)
    rows = {}
    for w in missing:
        e = es.get(w)
        if e is None:
            continue
        c = convert(src[w].split(), w, to)
        if c == e and b.clean(c, PHONEMES[to]):
            rows[w] = " ".join(c)
    return {**m, "missing": len(missing), "kept": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare with the committed files; exit 1 if they differ")
    ap.add_argument("--report", action="store_true", help="measure, write nothing")
    args = ap.parse_args()
    version = subprocess.run(["espeak-ng", "--version"], capture_output=True, text=True).stdout.strip().split("\n")[0].split("Data at")[0].strip()
    rc = 0
    for to in ("uk", "us"):
        r = build(to)
        print(f"{OUT[to]:<8} {r['missing']:,} words the lexicon lacks | precision on attested words: {r['agreed']:,} agreed, "
              f"{r['right']:,} of them right ({r['precision']:.1%}; the two methods agree on {r['agreement']:.0%} of words) "
              f"| kept {len(r['kept']):,}")
        if r["precision"] < MIN_PRECISION:
            print(f"   !! under {MIN_PRECISION:.0%}: not writing"); rc = 1; continue
        text = "".join(f"{w}\t{r['kept'][w]}\n" for w in sorted(r["kept"]))
        d = REPO / "staging" / OUT[to]
        tsv = d / "backfill.tsv"
        if args.check:
            if not tsv.exists() or tsv.read_text(encoding="utf-8") != text:
                print(f"   !! {tsv.relative_to(REPO)} differs from what the script makes now"); rc = 1
            else:
                print(f"   {tsv.relative_to(REPO)} reproduces byte for byte")
        elif not args.report:
            tsv.write_text(text, encoding="utf-8")
            (d / "backfill-provenance.txt").write_text(PROVENANCE.format(to=to, version=version, **r, n=len(r["kept"])), encoding="utf-8")
            print(f"   wrote {tsv.relative_to(REPO)} and backfill-provenance.txt")
    return rc


PROVENANCE = """backfill.tsv: {n:,} words for lookup, not for training.
{to}: the row is the other accent's attested pronunciation (Wiktionary, gruut's
en-US from CMUdict) converted by the regular correspondences, kept only where
espeak-ng's voice for this accent agrees with it exactly.
Measured on this run, on the words attested in both accents: the two methods
agree on {agreed:,} of {tried:,} words, and of those {right:,} are exactly the
attested pronunciation ({precision:.1%}). Never merged into merged.tsv.
Made by scripts/backfill_english.py with {version}.
"""


if __name__ == "__main__":
    raise SystemExit(main())
