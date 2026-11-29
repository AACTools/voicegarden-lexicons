#!/usr/bin/env python3
"""Pinyin and Jyutping to IPA, in the notation of our own Chinese lexicons.

The syllable tables in tables/ were not written by hand. learn_tables.py
derived them from (romanisation, IPA) pairs in kaikki.org's extraction of
the English Wiktionary, passing every IPA through this repository's own
normaliser and Mandarin fold, so the output is in the notation of
staging/cmn and staging/yue. A majority vote settles each syllable, and
the vote counts stay in the tables.

What the converter does with a sequence of syllables:

Mandarin (staging/cmn; the fold of scripts/fold_mandarin.py)
  * the tone category as a digit token after each syllable (1-4)
  * a third tone before a third tone is written 2. In the source pairs
    this holds by 4,808 to 23 for a word-initial syllable, and the
    lexicon behaves the same way: agreement with it falls from 98.8% to
    95.9% without the rule
  * neutral tone (5): no digit word-initially; otherwise a digit keyed
    to the previous syllable (after 1 write 2, after 2 write 3, after 3
    write 4, after 4 write 1) and a lenited initial. These four rules
    rest on 3 to 9 pairs each (the word-final case after tone 1, on
    1,300). They are what the lexicon does with 的, 個, 吧, 子, but they
    are thinly attested
  * erhua: CC-CEDICT's 'X r5' is the syllable 'Xr', itself a table entry
  * no tone change for 一 and 不. The lexicon writes each both ways in
    roughly equal numbers, so there is no convention to match
    (docs/chinese-readings.md)

Cantonese (staging/yue)
  * tone as superscript tokens: 1 -> ⁵ ⁵, 2 -> ³ ⁵, 3 -> ³ ³, 4 -> ² ¹,
    5 -> ¹ ³, 6 -> ² ²; on a checked syllable (ending p̚ t̚ k̚) 1 -> ⁵,
    3 -> ³, 6 -> ². Each is the large majority reading in the pairs
  * changed tones (⁻ ³ ⁵, in 3.9% of the lexicon's rows) are not
    produced: neither Unihan nor CC-CEDICT records them

A syllable the tables have never seen is rejected: convert() returns
None and the caller drops the word. Nothing is guessed. For Unihan's
reading of a single character (parse_marked with whole_tokens) a token
with one tone mark counts as one syllable, so that one which is not a
syllable (𥦷 'wòng') is rejected rather than split in two; a token with
two tone marks is a compound character (瓲 'túnwǎ') and is read as two.

    python3 scripts/chinese_readings/zh2ipa.py cmn "nǐ hǎo" "yi1 ding4"
    python3 scripts/chinese_readings/zh2ipa.py yue "nei5 hou2"
"""
from __future__ import annotations

import re
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLES = HERE / "tables"
TONE_MARK = {"\u0304": "1", "\u0301": "2", "\u030c": "3", "\u0300": "4"}
SUP_DIGIT = str.maketrans("¹²³⁴⁵⁶", "123456")
Syllables = list[tuple[str, str]]        # [(syllable base, tone), ...]


def detone_marked(syl: str) -> tuple[str, str]:
    """'nǚ' -> ('nü', '3'); no tone mark means the neutral tone, '5'."""
    base: list[str] = []
    tone = "5"
    for ch in unicodedata.normalize("NFD", syl):
        if unicodedata.combining(ch):
            t = TONE_MARK.get(ch)
            if t:
                tone = t
                continue
            base.append(ch)
        else:
            base.append(ch)
    return unicodedata.normalize("NFC", "".join(base)).lower(), tone


def load_table(path: Path) -> dict[tuple[str, str], tuple[str, int, int]]:
    """(base, tone) -> (segments, majority count, total count). For yue the
    segments string carries the tone glyphs after a tab."""
    out: dict[tuple[str, str], tuple[str, int, int]] = {}
    for line in path.open(encoding="utf-8"):
        parts = line.rstrip("\n").split("\t")
        out[(parts[0], parts[1])] = ("\t".join(parts[2:-2]), int(parts[-2]), int(parts[-1]))
    return out


class Cmn:
    LENITE = {"p": "b", "t": "d", "k": "ɡ", "t͡ɕ": "d͡ʑ", "ʈ͡ʂ": "ɖ͡ʐ", "t͡s": "d͡z"}
    NEUTRAL_AFTER = {"1": "2", "2": "3", "3": "4", "4": "1", "5": "1"}
    NUMERAL = frozenset("零〇一二三四五六七八九十百千万亿萬兩两廿卅")
    DATE_UNIT = frozenset("月日号號年时時点點周週星期礼拜禮拜")

    def __init__(self, tab: Path = TABLES):
        self.table = load_table(tab / "cmn_syllables.tsv")
        self.inventory = {b for (b, _t) in self.table}
        self.by_base: dict[str, dict[str, str]] = {}
        for (b, t), (seg, _n_maj, _n_tot) in self.table.items():
            self.by_base.setdefault(b, {})[t] = seg

    # ------------------------------------------------------------ parsing
    def parse_marked(self, text: str, whole_tokens: bool = False) -> Syllables | None:
        """Tone-marked pinyin as Wiktionary and Unihan write it: syllables
        separated by spaces or apostrophes, or glued together.

        With whole_tokens (Unihan's reading of one character) a token with
        one tone mark is one syllable, known or not: it is never split.
        Otherwise 𥦷 'wòng', which is not a syllable, reads as 'wò' + 'ng'."""
        text = text.strip().lower()
        out: Syllables = []
        for p in [p for p in re.split(r"[\s'’\-,.?!]+", text) if p]:
            if not re.fullmatch(r"[a-z\u0300-\u036f]+", unicodedata.normalize("NFD", p)):
                return None
            segs = self._segment(p, whole_tokens)
            if not segs:
                return None
            out.extend(segs[0])
        return out

    def parse_numbered(self, text: str) -> Syllables | None:
        """CC-CEDICT's spelling: 'ni3 hao3', 'hua1 r5', 'nu:3' or 'nv3'."""
        out: Syllables = []
        for p in text.strip().lower().split():
            m = re.fullmatch(r"([a-z]+:|[a-z]+)([1-5])", p)
            if not m:
                return None
            base, tone = m.group(1), m.group(2)
            base = unicodedata.normalize("NFC", base.replace("u:", "ü").replace("v", "ü"))
            if base == "r" and tone == "5" and out:
                out[-1] = (out[-1][0] + "r", out[-1][1])      # erhua suffix
                continue
            out.append((base, tone))
        return out

    def _segment(self, p: str, whole_tokens: bool = False) -> list[Syllables]:
        """Every way to read a glued, tone-marked string as known syllables.
        A syllable carries a tone mark unless it is a final neutral one."""
        n = len(p)
        marks = sum(1 for ch in unicodedata.normalize("NFD", p) if unicodedata.combining(ch) and ch in TONE_MARK)
        if whole_tokens and marks <= 1:
            return [[detone_marked(p)]]        # one syllable, known or not
        memo: dict[int, list[Syllables]] = {}

        def rec(i: int) -> list[Syllables]:
            if i == n:
                return [[]]
            if i in memo:
                return memo[i]
            res: list[Syllables] = []
            for j in range(i + 1, n + 1):
                base, tone = detone_marked(p[i:j])
                if base not in self.inventory:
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
        if not res:
            res = [[detone_marked(p)]]        # one unknown syllable: will be rejected
        res.sort(key=lambda s: (sum(1 for _b, t in s if t == "5"), len(s)))
        return res

    # ------------------------------------------------------------ segments
    def segments(self, base: str, tone: str) -> str | None:
        tones = self.by_base.get(base)
        if not tones:
            return None
        if tone in tones:
            return tones[tone]
        toned = {t: s for t, s in tones.items() if t != "5"}
        if tone == "5":
            # a neutral-tone syllable from a toned one: lenited initial,
            # ɤ -> ə (the lexicon's 'd i', 'd͡z z̩', 'ɡ ə')
            src = (toned.get("4") or next(iter(toned.values()))) if toned else None
            toks = src.split() if src else []
            if toks and toks[0] in self.LENITE:
                toks[0] = self.LENITE[toks[0]]
            if toks and toks[-1] == "ɤ":
                toks[-1] = "ə"
            return " ".join(toks) or None
        if toned:
            # tones 1-4 share segments: any toned form of the base will do
            return next(iter(toned.values()))
        # a toned syllable known only in its neutral form (rare): un-lenite
        src = tones.get("5")
        if src is None:
            return None
        toks = src.split()
        unlenite = {v: k for k, v in self.LENITE.items()}
        if toks and toks[0] in unlenite:
            toks[0] = unlenite[toks[0]]
        return " ".join(toks)

    # ------------------------------------------------------------ tone change
    def _own_tone(self, base: str) -> str | None:
        """the toned reading of a syllable base, when it has exactly one"""
        tones = {t for (b, t) in self.table if b == base and t != "5"}
        return next(iter(tones)) if len(tones) == 1 else None

    def spoken_tones(self, syls: Syllables, word: str, tone_behind=None) -> Syllables:
        """一 and 不 as they are said in a word, not as they are cited.

        一 is second tone before a fourth tone and fourth tone before any
        other; 不 is second tone before a fourth tone. A neutral-tone
        syllable after them counts with the tone it has when stressed
        (一個: 個 is a fourth-tone syllable, so 一 is second tone). That
        tone is looked up in the tables when the syllable has one, and
        otherwise asked of `tone_behind(i)`, which is given the place of
        the syllable in `word`. Neither changes when it ends the word, and
        in a number or a date 一 keeps its own tone (一月, 第十一).
        `word` needs one character per syllable; otherwise the syllables
        come back as they are.

        The lexicon follows this for 不 in about nine words in ten and for
        一 in about three in four; the rest are dates, ordinals, a 一 that
        belongs to the word before it (統一性), and Wiktionary's own slips.
        Applied to CC-CEDICT's readings, which carry citation tones, it
        makes about ten words agree with the lexicon for every one it
        makes disagree (docs/chinese-readings.md)."""
        syls = list(syls)
        if len(syls) < 2 or len(word) != len(syls):
            return syls
        if all(c in self.NUMERAL or c in self.DATE_UNIT for c in word) or "第" in word or "初" in word:
            return syls
        for i, (base, tone) in enumerate(syls[:-1]):
            following = syls[i + 1][1]
            if following == "5":
                following = self._own_tone(syls[i + 1][0]) or (tone_behind(i + 1) if tone_behind else None) or ""
            if following not in ("1", "2", "3", "4"):
                continue
            if word[i] == "不" and base == "bu" and tone == "4" and following == "4":
                syls[i] = (base, "2")
            elif word[i] == "一" and base == "yi" and tone == "1":
                syls[i] = (base, "2" if following == "4" else "4")
        return syls

    # ------------------------------------------------------------ convert
    def convert(self, syls: Syllables, sandhi: bool = True) -> str | None:
        out: list[str] = []
        for i, (base, tone) in enumerate(syls):
            seg = self.segments(base, tone)
            if seg is None:
                return None
            out.extend(seg.split())
            if tone == "5":
                if i > 0:
                    out.append(self.NEUTRAL_AFTER.get(syls[i - 1][1], "1"))
                continue
            digit = tone
            if sandhi and tone == "3" and i + 1 < len(syls) and syls[i + 1][1] == "3":
                digit = "2"
            out.append(digit)
        return " ".join(out)


class Yue:
    TONE_OPEN = {"1": "⁵ ⁵", "2": "³ ⁵", "3": "³ ³", "4": "² ¹", "5": "¹ ³", "6": "² ²"}
    TONE_CHECKED = {"1": "⁵", "3": "³", "6": "²"}

    def __init__(self, tab: Path = TABLES):
        self.table = load_table(tab / "yue_syllables.tsv")
        self.by_base: dict[str, dict[str, tuple[str, str]]] = {}
        for (b, t), (seg_glyph, _n_maj, _n_tot) in self.table.items():
            seg, glyph = seg_glyph.split("\t")
            self.by_base.setdefault(b, {})[t] = (seg, glyph)
        self.inventory = set(self.by_base)
        # a (base, tone) key seen fewer than 3 times whose segments differ
        # from the base's dominant segments is an alignment slip (the IPA
        # belonged to another reading): use the dominant segments
        self.denoised = 0
        votes: dict[str, dict[str, int]] = {}
        for (b, _t), (seg_glyph, n_maj, _n_tot) in self.table.items():
            seg = seg_glyph.split("\t")[0]
            votes.setdefault(b, {})
            votes[b][seg] = votes[b].get(seg, 0) + n_maj
        dominant = {b: max(v, key=v.get) for b, v in votes.items()}
        for (b, t), (seg_glyph, _n_maj, n_tot) in self.table.items():
            seg, glyph = seg_glyph.split("\t")
            if n_tot < 3 and seg != dominant[b]:
                self.by_base[b][t] = (dominant[b], glyph)
                self.denoised += 1

    def parse(self, text: str) -> Syllables | None:
        out: Syllables = []
        for p in text.strip().lower().split():
            m = re.fullmatch(r"([a-z]+)([1-6¹²³⁴⁵⁶])", p)
            if not m:
                return None
            out.append((m.group(1), m.group(2).translate(SUP_DIGIT)))
        return out or None

    def convert(self, syls: Syllables) -> str | None:
        out: list[str] = []
        for base, tone in syls:
            tones = self.by_base.get(base)
            if not tones:
                return None
            if tone in tones:
                seg, glyph = tones[tone]
            else:
                seg = next(iter(tones.values()))[0]
                checked = bool(re.search(r"[ptk]̚$", seg))
                glyph = (self.TONE_CHECKED if checked else self.TONE_OPEN).get(tone)
                if glyph is None:
                    return None
            out.extend(seg.split())
            out.extend(glyph.split())
        return " ".join(out)


if __name__ == "__main__":
    # zh2ipa.py LANG READING [READING ...]: a spot check of the tables,
    # read the way build_chinese_readings.py reads a source
    args = sys.argv[1:]
    lang, readings = (args[0], args[1:]) if args else (None, [])
    if lang not in ("cmn", "yue") or not readings:
        sys.exit("usage: zh2ipa.py cmn|yue [WORD:]READING [[WORD:]READING ...]\n"
                 "       cmn takes numbered pinyin as CC-CEDICT writes it (ni3 hao3) or tone-marked\n"
                 "       pinyin, read as Unihan's readings are: a token with one tone mark is one\n"
                 "       syllable. yue takes jyutping (nei5 hou2).")
    if lang == "cmn":
        cmn = Cmn()

        def parse(text: str) -> Syllables | None:
            if re.fullmatch(r"[a-zü:]+[1-5](\s+[a-zü:]+[1-5])*", text.lower()):
                return cmn.parse_numbered(text)
            return cmn.parse_marked(text, whole_tokens=True)
        convert = cmn.convert
    else:
        yue = Yue()
        parse, convert = yue.parse, yue.convert
    for item in readings:
        word, _, reading = item.rpartition(":")       # "不是:bu4 shi4": with the word, 一 and 不 take spoken tones
        syls = parse(reading)
        if syls and word:
            syls = cmn.spoken_tones(syls, word)
        print(f"{reading}\t{convert(syls) if syls else '(not read as syllables)'}")
