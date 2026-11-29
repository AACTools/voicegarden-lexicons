#!/usr/bin/env python3
"""Score pronunciations by sound, not by string.

Exact string match between an IPA reference and a prediction conflates
two things: the prediction has different sounds, or it writes the same
sounds differently (ɪ for i, ɔ for o, a dotted syllable boundary, a
stress mark one source marks and the other does not). Comparing two
systems that use different notation, or one system against a reference
from another source, needs a measure of the first that is deaf to the
second.

This module aligns two pronunciations segment by segment. A substitution
costs the share of articulatory features that differ between the two
segments (PanPhon's feature table: ɪ/i differ in one feature, t/k in
several, p/b in voicing and place), an insertion or deletion costs 1.
Length, stress and tone are handled separately so they can be reported
separately: a tone language should not be told its tones are wrong only
because a source omits tone marks, and a language without lexical stress
should not be charged for a missing ˈ.

Per pair it returns:
  cost          total alignment cost / number of reference segments
  aligned       segments aligned to a segment
  exact         ... of which differing in no feature
  near          ... differing in exactly one feature
  related       ... differing in two or three
  different     ... differing in four or more
  inserted, deleted
  length_diff   aligned pairs whose length mark differs (ː, ˑ, macron)
  stress_diff   aligned pairs where one side is stressed and the other not
  tone_diff     aligned pairs whose tone differs (tone-bearing segments)
  tone_cost     |register difference| / 4 for tones written as contours,
                1 where one side has a tone and the other none

Usage:
  phone_distance.py --selftest
  phone_distance.py DUMP.tsv OUT.json [--langs a,b] [--min-n 50]
    DUMP.tsv: <lang>\\t<word>\\t<reference>\\t<prediction> per line
  phone_distance.py --pair "ref ipa" "hyp ipa"     # one pair, all fields
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict

from panphon.featuretable import FeatureTable

FT = FeatureTable()
SYL = FT.names.index("syl")     # index of the syllabic feature in a vector


def is_syllabic(vec: list[int]) -> bool:
    return vec[SYL] == 1

CHAO = {"˥": 5, "˦": 4, "˧": 3, "˨": 2, "˩": 1}
SUP = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9"}
# accents that carry tone or stress rather than a segmental property
TONAL_ACCENTS = "\u0300\u0301\u030c"  # grave, acute, caron
LONG = "\u02d0\u02d1\u0304"           # ː ˑ macron
SHORT = "\u0306"                      # breve
STRESS = "\u02c8\u02cc"               # ˈ ˌ
BREAKS = ".|‖-‿"


TIE = re.compile("[\u0361\u035c]")        # tie bars joining an affricate


def _norm(text: str) -> str:
    """Spell everything the way the feature table spells it: the IPA letter
    ɡ (it does not know ASCII g), and affricates with a tie bar."""
    text = unicodedata.normalize("NFC", text)
    for a, b in (("ʤ", "d͡ʒ"), ("ʧ", "t͡ʃ"), ("ʦ", "t͡s"), ("ʣ", "d͡z"), ("ʧ", "t͡ʃ")):
        text = text.replace(a, b)
    return text.replace("g", "ɡ")


def featurise(base: str) -> list[tuple[str, list[int]]]:
    """(text, vector) for each segment of `base`. An affricate is split
    into its stop and its fricative, so that t͡ʃ, t ʃ and ʧ all give the
    same two segments. A base the table does not know becomes one unknown
    segment rather than nothing: a symbol must never vanish from a
    comparison."""
    segs: list[tuple[str, list[int]]] = []
    for part in TIE.split(base):
        if part:
            segs += [(part, v) for v in FT.word_to_vector_list(part, numeric=True)]
    if not segs:
        segs = [(base, [0] * len(FT.names))]
    return segs


def parse(text: str) -> list[dict]:
    """A pronunciation (space-separated tokens) as a list of segments,
    each carrying the marks that belong to it. A stress mark (ˈ ˌ) holds
    for the segments after it up to the next syllable break. Length and
    tone marks belong to the segment they follow; a tone written as its
    own token (² ¹, ⁻) belongs to the segment before it."""
    out: list[dict] = []
    stress = ""
    for tok in _norm(text).split():
        chunks: list[list[str]] = [[]]   # base characters, one list per syllable
        chunk_stress = [stress]          # the stress in force when each chunk began
        marks: list[tuple[int, str, str]] = []
        for ch in tok:
            if ch in CHAO:
                marks.append((len(chunks) - 1, "tone", str(CHAO[ch])))
            elif ch in SUP:
                marks.append((len(chunks) - 1, "tone", SUP[ch]))
            elif ch.isdigit() or ch == "\u207b":          # ⁻ separates citation and sandhi tone
                marks.append((len(chunks) - 1, "tone", ch))
            elif ch in TONAL_ACCENTS:
                marks.append((len(chunks) - 1, "tone", {"\u0300": "1", "\u0301": "5", "\u030c": "4"}[ch]))
            elif ch in LONG:
                marks.append((len(chunks) - 1, "length", "long"))
            elif ch in SHORT:
                marks.append((len(chunks) - 1, "length", "short"))
            elif ch in STRESS:
                stress = "P" if ch == "\u02c8" else "S"
                if chunks[-1]:
                    chunks.append([])     # what follows the mark is a new syllable
                    chunk_stress.append(stress)
            elif ch in BREAKS:
                chunks.append([])
                stress = ""
                chunk_stress.append("")
            else:
                chunks[-1].append(ch)
        for c, chars in enumerate(chunks):
            base = "".join(chars)
            own = [m for m in marks if m[0] == c]
            if not base:
                # nothing segmental here (a lone tone token, or a mark after
                # a break): its marks belong to the previous segment
                if out:
                    for _p, kind, val in own:
                        if kind == "tone":
                            out[-1]["tone"] += val
                        else:
                            out[-1][kind] = val
                continue
            for text, v in featurise(base):
                out.append({"text": text, "vec": v, "known": any(v), "stress": chunk_stress[c], "tone": "", "length": ""})
            for _p, kind, val in own:
                if kind == "tone":
                    out[-1]["tone"] += val
                else:
                    out[-1][kind] = val
    return out


def feat_diff(a: list[int], b: list[int]) -> int:
    return sum(1 for x, y in zip(a, b) if x != y)


def align(ref: list[dict], hyp: list[dict]) -> list[tuple[int | None, int | None]]:
    """Levenshtein alignment with feature-difference substitution costs."""
    n, m = len(ref), len(hyp)
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = float(i)
    for j in range(m + 1):
        d[0][j] = float(j)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            a, b = ref[i - 1], hyp[j - 1]
            if a["known"] and b["known"]:
                sub = feat_diff(a["vec"], b["vec"]) / len(a["vec"])
            else:
                sub = 0.0 if a["text"] == b["text"] else 1.0
            d[i][j] = min(d[i - 1][j - 1] + sub, d[i - 1][j] + 1.0, d[i][j - 1] + 1.0)
    # walk back
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0:
            a, b = ref[i - 1], hyp[j - 1]
            sub = feat_diff(a["vec"], b["vec"]) / len(a["vec"]) if a["known"] and b["known"] else (0.0 if a["text"] == b["text"] else 1.0)
            if abs(d[i][j] - (d[i - 1][j - 1] + sub)) < 1e-9:
                pairs.append((i - 1, j - 1))
                i, j = i - 1, j - 1
                continue
        if i > 0 and abs(d[i][j] - (d[i - 1][j] + 1.0)) < 1e-9:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    return pairs[::-1]


def tone_value(tone: str):
    """None, or the tone as register number(s). A lone digit is a
    category or a level register; two digits are a contour."""
    tone = tone.replace("\u207b", "").replace("-", "")
    if not tone:
        return None
    digits = [int(c) for c in tone if c.isdigit()]
    if not digits:
        return None
    return digits


def distance(ref_text: str, hyp_text: str) -> dict:
    ref, hyp = parse(ref_text), parse(hyp_text)
    res = {"cost": 0.0, "aligned": 0, "exact": 0, "near": 0, "related": 0, "different": 0,
           "inserted": 0, "deleted": 0, "length_diff": 0, "stress_diff": 0, "tone_diff": 0, "tone_cost": 0.0,
           "ref_segments": len(ref), "hyp_segments": len(hyp)}
    if not ref and not hyp:
        return res
    total = 0.0
    for i, j in align(ref, hyp):
        if i is None:
            res["inserted"] += 1
            total += 1.0
            continue
        if j is None:
            res["deleted"] += 1
            total += 1.0
            continue
        a, b = ref[i], hyp[j]
        res["aligned"] += 1
        k = feat_diff(a["vec"], b["vec"]) if a["known"] and b["known"] else (0 if a["text"] == b["text"] else 99)
        bucket = "exact" if k == 0 else "near" if k == 1 else "related" if k <= 3 else "different"
        res[bucket] += 1
        total += (k / len(a["vec"])) if a["known"] and b["known"] else (0.0 if k == 0 else 1.0)
        if a["length"] != b["length"]:
            res["length_diff"] += 1
        if is_syllabic(a["vec"]) and is_syllabic(b["vec"]) and bool(a["stress"]) != bool(b["stress"]):
            res["stress_diff"] += 1
        ta, tb = tone_value(a["tone"]), tone_value(b["tone"])
        if ta is not None or tb is not None:
            if ta is None or tb is None:
                res["tone_diff"] += 1
                res["tone_cost"] += 1.0
            elif ta != tb:
                res["tone_diff"] += 1
                # one number each: register or category distance; contours: mean register
                ma = sum(ta) / len(ta) if len(ta) > 1 else ta[0]
                mb = sum(tb) / len(tb) if len(tb) > 1 else tb[0]
                if len(ta) != len(tb):
                    res["tone_cost"] += 1.0
                else:
                    res["tone_cost"] += min(abs(ma - mb), 4) / 4
    res["cost"] = total / max(len(ref), 1)
    return res


KEYS = ("cost", "aligned", "exact", "near", "related", "different", "inserted", "deleted",
        "length_diff", "stress_diff", "tone_diff", "tone_cost")


def score(pairs: list[tuple[str, str, bool]]) -> dict:
    """Aggregate over (reference, prediction, exact_string_match) pairs."""
    n = len(pairs)
    agg = defaultdict(float)
    for r, h, exact in pairs:
        for k, v in distance(r, h).items():
            agg[k] += v
    out = {"n": n, "exact_string": sum(e for _r, _h, e in pairs) / max(n, 1),
           "mean_cost": agg["cost"] / max(n, 1),
           "near_or_exact_share": (agg["exact"] + agg["near"]) / max(agg["aligned"], 1),
           "exact_share": agg["exact"] / max(agg["aligned"], 1)}
    # shares over aligned segments; rates over reference segments
    for k in ("related", "different", "length_diff", "stress_diff", "tone_diff"):
        out[k + "_per_ref_segment"] = agg[k] / max(agg["ref_segments"], 1) if "ref_segments" in agg else None
    for k in ("inserted", "deleted"):
        out[k + "_per_ref_segment"] = agg[k] / max(agg["ref_segments"], 1)
    out["tone_cost_per_tone_diff"] = agg["tone_cost"] / max(agg["tone_diff"], 1) if agg["tone_diff"] else None
    out["aligned"] = int(agg["aligned"])
    out["ref_segments"] = int(agg["ref_segments"])
    return out


def selftest() -> int:
    cases = [
        ("k æ t", "k æ t", {"exact": 3, "cost": 0.0}),
        ("k ɪ t", "k i t", {"near": 1, "exact": 2}),         # ɪ/i: one feature apart
        ("k æ t", "k ɛ t", {"related": 1, "exact": 2}),     # æ/ɛ: two features apart
        ("k æ t", "b æ t", {"different": 1}),                 # p/b/k: place and voicing
        ("k æ t", "k æ", {"deleted": 1}),                     # a dropped segment
        ("k æ t", "k æ t s", {"inserted": 1}),
        ("t͡ʃ ɔː t", "t ʃ ɔ t", {"length_diff": 1, "exact": 4}),   # same affricate spelled two ways; length folded
        ("ʧɔːt", "t͡ʃ ɔ t", {"length_diff": 1, "exact": 4}),       # ʧ = t͡ʃ
        ("ˈk æ t", "k æ t", {"stress_diff": 1, "cost": 0.0}),  # stress marked on one side only
        ("m a˥˩", "m a˥˩", {"tone_diff": 0, "cost": 0.0}),
        ("m a˥˩", "m a˥", {"tone_diff": 1}),
        ("m a˥˩", "m a", {"tone_diff": 1, "tone_cost": 1.0}),
        ("n ɪ˧˥ x a ʊ˥˩", "n i˧˥ x a ʊ˥˩", {"near": 1, "tone_diff": 0}),
        ("g əˈʁɑ̃", "ɡ ə ʁ ɑ̃", {"exact": 4, "stress_diff": 1}),   # ASCII g = ɡ; stress marked on one side
        ("k æ t", "Q k æ t", {"inserted": 1, "cost": 1 / 3}),     # an unknown symbol is a segment, not nothing
    ]
    bad = 0
    for ref, hyp, want in cases:
        got = distance(ref, hyp)
        for k, v in want.items():
            if abs(got[k] - v) > 1e-9:
                bad += 1
                print(f"FAIL {ref!r} vs {hyp!r}: {k} = {got[k]}, expected {v}")
    print("phone_distance selftest:", "OK" if not bad else f"{bad} failures", f"({len(cases)} cases)")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--pair", nargs=2, metavar=("REF", "HYP"))
    ap.add_argument("--langs")
    ap.add_argument("--min-n", type=int, default=50, help="languages with fewer pairs are listed, not scored")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.pair:
        print(json.dumps(distance(*args.pair), indent=1, ensure_ascii=False))
        return 0
    if not args.dump or not args.out:
        ap.print_usage()
        return 2
    want = set(args.langs.split(",")) if args.langs else None
    rows: dict[str, list] = defaultdict(list)
    for line in open(args.dump, encoding="utf-8"):
        lang, _word, ref, hyp = line.rstrip("\n").split("\t")[:4]
        if want and lang not in want:
            continue
        rows[lang].append((ref, hyp, unicodedata.normalize("NFC", ref) == unicodedata.normalize("NFC", hyp)))
    res = {}
    for lang in sorted(rows):
        if len(rows[lang]) >= args.min_n:
            res[lang] = score(rows[lang])
    json.dump(res, open(args.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"{len(res)} languages scored (of {len(rows)} with rows), {sum(len(v) for v in rows.values()):,} pairs -> {args.out}")
    print(f"{'language':<10}{'n':>7}{'exact':>8}{'near+exact':>12}{'cost':>7}{'stress':>8}{'tone':>7}")
    for lang, r in sorted(res.items(), key=lambda kv: -kv[1]["n"])[:25]:
        print(f"{lang:<10}{r['n']:>7}{r['exact_share']:>8.1%}{r['near_or_exact_share']:>12.1%}{r['mean_cost']:>7.3f}"
              f"{(r['stress_diff_per_ref_segment'] or 0):>8.1%}{(r['tone_diff_per_ref_segment'] or 0):>7.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
