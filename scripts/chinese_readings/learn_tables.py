#!/usr/bin/env python3
"""Learn the syllable tables that zh2ipa.py converts with.

Input: raw/kaikki_cmn.tsv and raw/kaikki_yue.tsv, written by
extract_kaikki.py from kaikki.org's "Chinese" dump. Each line is a word,
its pinyin or Jyutping, and the IPA Wiktionary gives for that reading.

For each pair the romanisation is split into syllables and the IPA into
the same number; a pair whose counts differ is dropped, so only aligned
pairs vote. Every IPA syllable passes through this repository's own
harvest_kaikki.normalise_ipa and, for Mandarin, fold_mandarin.fold_tokens,
so the tables are in the notation of staging/cmn and staging/yue.

Three things in the Mandarin tables are not a plain vote:

  * glued pinyin ('shèhuì') is segmented over the syllable bases seen as
    whole words, keeping only a reading with as many syllables as the IPA
  * the apical vowels and the r- initial are written as the lexicon
    writes them (see to_lexicon_convention)
  * neutral-tone syllables are keyed apart from toned ones, because the
    lexicon lenites their initials

Outputs (tables/):
  cmn_syllables.tsv      base, tone, segments, majority count, total count
  yue_syllables.tsv      base, tone, segments, tone glyphs, majority count, total count
  cmn_tone_context.tsv  (tone, previous tone, next tone) -> tone digits written
  yue_tone_context.tsv  (tone, open or checked) -> tone glyphs written
  cmn_contours.tsv      pinyin tone -> Chao contours seen before the fold
  *_contested.txt       keys that got more than one distinct IPA

The committed tables came from the dump of 2026-10-30. To relearn:

    python3 scripts/chinese_readings/extract_kaikki.py [DUMP.jsonl]
    python3 scripts/chinese_readings/learn_tables.py [cmn] [yue]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
RAW = REPO / "runs-chinese" / "raw"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts"))
import fold_mandarin  # noqa: E402
import harvest_kaikki  # noqa: E402
from zh2ipa import TONE_MARK, detone_marked  # noqa: E402

SUPS = set("⁰¹²³⁴⁵⁶⁷⁸⁹")


# ---------------------------------------------------------------- pinyin
def split_pinyin(text: str, n_expected: int | None = None, inventory: set[str] | None = None) -> list[tuple[str, str]] | None:
    """Pinyin -> [(base, tone), ...]. Wiktionary separates syllables with
    spaces or apostrophes but also glues them ('shèhuì', 'bàba')."""
    text = text.strip().lower()
    parts = [p for p in re.split(r"[\s'’\-,.?!]+", text) if p]
    out: list[tuple[str, str]] = []
    for idx, p in enumerate(parts):
        p_nfd = unicodedata.normalize("NFD", p)
        if not re.fullmatch(r"[a-z\u0300-\u036f]+", p_nfd):
            return None
        nmarks = sum(1 for ch in p_nfd if unicodedata.combining(ch) and ch in TONE_MARK)
        if inventory is not None:
            segs = segment_glued(p, inventory)
            if not segs and nmarks <= 1:
                segs = [[detone_marked(p)]]          # one unknown syllable
            if not segs:
                return None
            if n_expected is not None:
                want = n_expected - len(out) - (len(parts) - 1 - idx)
                cands = [s for s in segs if len(s) == want]
                if not cands:
                    return None
                segs = cands
            out.extend(segs[0])
            continue
        if nmarks > 1:
            return None
        out.append(detone_marked(p))
    return out


def segment_glued(p: str, inventory: set[str]) -> list[list[tuple[str, str]]]:
    """Every segmentation of a glued, tone-marked string into known bases.
    Each syllable carries one tone mark, except a final neutral one."""
    n = len(p)
    memo: dict[int, list[list[tuple[str, str]]]] = {}

    def rec(i: int) -> list[list[tuple[str, str]]]:
        if i == n:
            return [[]]
        if i in memo:
            return memo[i]
        res: list[list[tuple[str, str]]] = []
        for j in range(i + 1, n + 1):
            base, tone = detone_marked(p[i:j])
            if base not in inventory:
                continue
            nmarks = sum(1 for ch in unicodedata.normalize("NFD", p[i:j])
                         if unicodedata.combining(ch) and ch in TONE_MARK)
            if nmarks == 0 and j != n:
                continue
            for rest in rec(j):
                res.append([(base, tone)] + rest)
        memo[i] = res
        return res

    res = rec(0)
    res.sort(key=lambda s: (sum(1 for _b, t in s if t == "5"), len(s)))   # all toned, then fewest
    return res


def learn_inventory(raw: Path) -> set[str]:
    """Syllable bases seen as a WHOLE word whose IPA is one syllable, with
    at most one tone mark: glued multi-syllable words are left out."""
    inv: Counter[str] = Counter()
    for line in (raw / "kaikki_cmn.tsv").open(encoding="utf-8"):
        _word, rom, ipa = line.rstrip("\n").split("\t")
        n_ipa = len(re.sub(r"ˀ ", "ˀ", unicodedata.normalize("NFC", ipa).strip()).split())
        if n_ipa != 1:
            continue
        parts = [p for p in re.split(r"[\s'’\-,.?!]+", rom.strip().lower()) if p]
        if len(parts) != 1:
            continue
        p = parts[0]
        if not re.fullmatch(r"[a-z\u0300-\u036f]+", unicodedata.normalize("NFD", p)):
            continue
        nmarks = sum(1 for ch in unicodedata.normalize("NFD", p)
                     if unicodedata.combining(ch) and ch in TONE_MARK)
        if nmarks <= 1:
            inv[detone_marked(p)[0]] += 1
    return set(inv)


# ---------------------------------------------------------------- jyutping
def split_jyutping(text: str) -> list[tuple[str, str]] | None:
    """'hyun² maa⁵' -> [('hyun', '2'), ('maa', '5')]. A changed tone
    ('⁻³⁵') is kept as 'X-Y' and never learned: Unihan has none."""
    text = text.strip().lower()
    out: list[tuple[str, str]] = []
    for p in text.split():
        m = re.fullmatch(r"([a-z]+)([1-6¹²³⁴⁵⁶])(?:⁻([1-6¹²³⁴⁵⁶]))?", p)
        if not m:
            return None
        digits = str.maketrans("¹²³⁴⁵⁶", "123456")
        t = m.group(2).translate(digits)
        if m.group(3):
            t += "-" + m.group(3).translate(digits)
        out.append((m.group(1), t))
    return out


# ---------------------------------------------------------------- IPA
def _fix_preglottal(toks: list[str]) -> list[str]:
    """harvest_kaikki.segment() attaches modifier letters to the PREVIOUS
    unit, so a word-initial ˀ arrives as a token of its own. WikiPron's
    tokenizer, which fold_mandarin.py was written for, kept 'ˀa' together:
    glue it to its vowel."""
    out: list[str] = []
    i = 0
    while i < len(toks):
        if toks[i] == "ˀ" and i + 1 < len(toks):
            out.append("ˀ" + toks[i + 1])
            i += 2
            continue
        out.append(toks[i])
        i += 1
    return out


def lexicon_tokens(syl_ipa: str, lang: str) -> list[str] | None:
    toks = harvest_kaikki.normalise_ipa(unicodedata.normalize("NFC", syl_ipa)).split()
    if lang == "cmn":
        return fold_mandarin.fold_tokens(_fix_preglottal(toks)) or None
    return toks or None


def split_ipa_syllables(ipa: str, n_syl: int, lang: str) -> list[list[str]] | None:
    """Split a kaikki IPA string (syllables separated by spaces in the
    dump) into exactly n_syl syllables; any other count is rejected."""
    ipa = re.sub(r"ˀ ", "ˀ", unicodedata.normalize("NFC", ipa).strip())   # ˀ and its vowel: one syllable
    parts = ipa.split()
    if len(parts) != n_syl:
        return None
    out: list[list[str]] = []
    for p in parts:
        f = lexicon_tokens(p, lang)
        if f is None:
            return None
        out.append(f)
    return out


def to_lexicon_convention(seg: str) -> str:
    """Current Wiktionary IPA against the lexicon's own convention. Each
    remap is justified by staging/cmn: the lexicon has z̩ 8,341 times and
    ɹ̩ never (zi, ci, si), ʐ̩ 13,670 times and ɻ̩ never (zhi, chi, shi, ri),
    and writes the r- initial as ʐ (6,257 times), keeping ɻ for 兒 and
    erhua codas. Without them about a quarter of the syllables are wrong."""
    toks = seg.split()
    out: list[str] = []
    for i, t in enumerate(toks):
        if t == "ɹ̩":
            t = "z̩"
        elif t == "ɻ̩":
            t = "ʐ̩"
        elif t == "ɻ" and i == 0:
            t = "ʐ"
        out.append(t)
    return " ".join(out)


# ---------------------------------------------------------------- learn
def learn(lang: str, raw: Path, tab: Path) -> dict:
    votes: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    tone_ctx: dict[tuple, Counter[str]] = defaultdict(Counter)
    contours: dict[str, Counter[str]] = defaultdict(Counter)
    inventory = learn_inventory(raw) if lang == "cmn" else None
    n_pairs = n_used = n_single = 0
    stat: Counter[str] = Counter()
    for line in (raw / f"kaikki_{lang}.tsv").open(encoding="utf-8"):
        _word, rom, ipa = line.rstrip("\n").split("\t")
        n_pairs += 1
        raw_parts = re.sub(r"ˀ ", "ˀ", unicodedata.normalize("NFC", ipa).strip()).split()
        if lang == "cmn":
            syls = split_pinyin(rom, n_expected=len(raw_parts), inventory=inventory)
        else:
            syls = split_jyutping(rom)
        if not syls:
            stat["romanisation unreadable"] += 1
            continue
        parts = split_ipa_syllables(ipa, len(syls), lang)
        if parts is None:
            stat["syllable counts differ"] += 1
            continue
        n_used += 1
        n_single += len(syls) == 1
        for i, ((base, tone), toks) in enumerate(zip(syls, parts)):
            prev_t = syls[i - 1][1] if i > 0 else ""
            next_t = syls[i + 1][1] if i + 1 < len(syls) else ""
            if lang == "cmn":
                digits: list[str] = []
                while toks and toks[-1] in ("1", "2", "3", "4", "5"):
                    digits.insert(0, toks.pop())
                votes[(base, tone)][to_lexicon_convention(" ".join(toks))] += 1
                tone_ctx[(tone, prev_t, next_t)]["".join(digits) or "-"] += 1
                m = re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁽⁾]+$", raw_parts[i].rstrip("/"))
                contours[tone][m.group(0) if m else "-"] += 1
            else:
                glyphs: list[str] = []
                while toks and toks[-1] and toks[-1][0] in SUPS | {"⁻"}:
                    glyphs.insert(0, toks.pop())
                seg = " ".join(toks)
                if "-" not in tone:                     # base tones only
                    votes[(base, tone)][seg + "\t" + " ".join(glyphs)] += 1
                checked = bool(re.search(r"[ptk]̚$", seg))
                tone_ctx[(tone, "checked" if checked else "open", "")][" ".join(glyphs) or "-"] += 1

    with (tab / f"{lang}_syllables.tsv").open("w", encoding="utf-8") as f:
        for (base, tone), c in sorted(votes.items()):
            seg, n_maj = c.most_common(1)[0]
            f.write(f"{base}\t{tone}\t{seg}\t{n_maj}\t{sum(c.values())}\n")
    with (tab / f"{lang}_tone_context.tsv").open("w", encoding="utf-8") as f:
        for k, c in sorted(tone_ctx.items()):
            f.write(f"{k}\t{c.most_common(6)}\n")
    if lang == "cmn":
        with (tab / "cmn_contours.tsv").open("w", encoding="utf-8") as f:
            for k, c in sorted(contours.items()):
                f.write(f"{k}\t{c.most_common(8)}\n")
    contested = sorted(((k, c) for k, c in votes.items() if len(c) > 1), key=lambda x: -sum(x[1].values()))
    with (tab / f"{lang}_contested.txt").open("w", encoding="utf-8") as f:
        for k, c in contested:
            f.write(f"{k}\t{c.most_common(5)}\n")
    return {"pairs": n_pairs, "aligned": n_used, "single_syllable_pairs": n_single,
            "keys": len(votes), "bases": len({b for b, _t in votes}),
            "contested_keys": len(contested), "dropped": dict(stat)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("langs", nargs="*", default=["cmn", "yue"])
    ap.add_argument("--raw", type=Path, default=RAW)
    ap.add_argument("--tables", type=Path, default=HERE / "tables")
    args = ap.parse_args()
    args.tables.mkdir(parents=True, exist_ok=True)
    record: dict[str, object] = {}
    dump = args.raw / "kaikki.org-dictionary-Chinese.jsonl"
    if dump.is_file():
        # where the tables came from: the dump itself, by content
        import hashlib
        digest = hashlib.sha256()
        with dump.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 22), b""):
                digest.update(chunk)
        record["dump"] = {"file": dump.name, "sha256": digest.hexdigest(), "bytes": dump.stat().st_size}
    for language in args.langs:
        record[language] = learn(language, args.raw, args.tables)
        print(f"{language}: {record[language]}")
    (args.tables / "learned.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
