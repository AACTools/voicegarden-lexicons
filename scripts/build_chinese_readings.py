#!/usr/bin/env python3
"""Fill the Mandarin and Cantonese lexicons with systematic readings.

Both lexicons come from Wiktionary, which pronounces about 21,000
Mandarin and 17,000 Cantonese single characters. Running text uses far
more, and a reader of Han script has to be able to pronounce any of
them. Two open sources read nearly every character:

  Unihan      kMandarin for 44,355 characters, kCantonese for 29,936.
              Unicode License.
  CC-CEDICT   Mandarin for 125,492 words, traditional and simplified.
              CC BY-SA 4.0.
  CC-Canto    Cantonese for 105,862 CC-CEDICT words and 34,335 of its own.
              CC BY-SA 3.0.

Neither is IPA. Each reading is converted with
scripts/chinese_readings/zh2ipa.py, whose syllable tables were learned
from the same Wiktionary extraction our lexicons come from, and the
result is measured against the lexicon on the words it already has
before anything is written. Those figures go into
audit/chinese-readings.json and into a provenance file beside each fill.

Cantonese has a word-level source too: CC-Canto (Pleco), Cantonese
readings for CC-CEDICT and a Cantonese-English dictionary, CC BY-SA 3.0.

The readings are only ever a fill: merge_sources.py adds them behind the
Wiktionary rows and never replaces one.

What is written:
  staging/cmn/unihan.tsv     single characters the lexicon lacked
  staging/cmn/cedict.tsv     words the lexicon lacked, in both spellings
  staging/yue/unihan.tsv     single characters the lexicon lacked
  staging/yue/cccanto.tsv    words the lexicon lacked, in both spellings
each with a .PROVENANCE.txt and a LICENSE file beside it.

Rules for what goes in:
  * a word is Han characters, with a middle dot allowed between them (the
    lexicon has 主馬達·敖外魯月). Words with digits or Latin letters are left out
  * a single character takes Unihan's reading; CC-CEDICT supplies one only
    where Unihan has none
  * a word of which one spelling is already in the lexicon gets that
    reading for its other spelling too, so that 中国 and 中國 are not
    pronounced differently: CC-CEDICT writes 一 and 不 with their citation
    tones where the lexicon applies the tone change. Only when both have
    the same number of tones, which is the test for their being one word
  * where a source gives a word several readings, the first entry wins
  * 一 and 不 take their spoken tones in the Mandarin words (zh2ipa.py)

The build measures against the lexicon as it stands without these files,
so running it again reproduces them exactly.

  python3 scripts/build_chinese_readings.py                fetch if needed, write
  python3 scripts/build_chinese_readings.py --no-fetch     only from runs-chinese/
  python3 scripts/build_chinese_readings.py --dry-run      measure, write nothing
  python3 scripts/build_chinese_readings.py --accept-new   use a source that has changed
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
import textwrap
import unicodedata
import urllib.request
import zipfile
from collections import Counter, defaultdict
from datetime import date
from functools import partial
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scripts" / "chinese_readings"))
import merge_sources  # noqa: E402
from zh2ipa import Cmn, Syllables, Yue  # noqa: E402

RAW = REPO / "runs-chinese" / "raw"
TABLES = REPO / "scripts" / "chinese_readings" / "tables"
AUDIT = REPO / "audit" / "chinese-readings.json"

UNIHAN_URL = "https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip"
UNIHAN_LICENSE_URL = "https://www.unicode.org/license.txt"
CEDICT_URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
CCCANTO_READINGS_URL = "https://cccanto.org/cccedict-canto-readings-150923.zip"
CCCANTO_URL = "https://cccanto.org/cccanto-170202.zip"

# The files the committed fill was built from. Both addresses serve
# "latest", so a fetch that no longer matches stops the build: new data
# means new rows in a published lexicon and should be a decision.
PINNED = {
    "Unihan.zip": "4c93ea9c1f636451729a840978f1667a53886af37ba854fdcce109721c63d43e",
    "cedict_1_0_ts_utf-8_mdbg.txt.gz": "62acf9c12741c663265943b055ce5268de5417dbd06b63f9e91508ccf88ef27d",
    "cccedict-canto-readings-150923.zip": "f6d99991791f49aaf96d97b2838a3ba9e057e060a5a9e24311cf851f8f71a950",
    "cccanto-170202.zip": "0cc9e600a19c02405064d6d227d96563c09da1a0af1c7717508c0f231028af27",
}

# https://www.unicode.org/license.txt as served with Unihan 18.0.0, verbatim.
UNICODE_LICENSE = """UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright © 1991-2026 Unicode, Inc.

NOTICE TO USER: Carefully read the following legal agreement. BY
DOWNLOADING, INSTALLING, COPYING OR OTHERWISE USING DATA FILES, AND/OR
SOFTWARE, YOU UNEQUIVOCALLY ACCEPT, AND AGREE TO BE BOUND BY, ALL OF THE
TERMS AND CONDITIONS OF THIS AGREEMENT. IF YOU DO NOT AGREE, DO NOT
DOWNLOAD, INSTALL, COPY, DISTRIBUTE OR USE THE DATA FILES OR SOFTWARE.

Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.

IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.
"""


# ---------------------------------------------------------------- sources
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure(name: str, url: str, args: argparse.Namespace) -> tuple[Path, str]:
    """The raw file, fetched if the cache lacks it, and its sha256."""
    path = RAW / name
    if not path.is_file():
        if args.no_fetch:
            raise SystemExit(f"{path} is not cached; run without --no-fetch")
        RAW.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "voicegarden-lexicons (Chinese readings)"})
        with urllib.request.urlopen(req, timeout=120) as r, path.open("wb") as out:
            out.write(r.read())
    digest = sha256(path)
    if digest != PINNED[name] and not args.accept_new:
        raise SystemExit(
            f"{name} is not the file the committed fill was built from.\n"
            f"  built from {PINNED[name]}\n"
            f"  in cache   {digest}\n"
            "New data means new rows in a published lexicon. Look at it with --dry-run\n"
            "first; if the change is wanted, re-run with --accept-new and update PINNED.\n"
            "The figures in the provenance files are measured again on every run.")
    return path, digest


def unihan_readings(zip_path: Path) -> tuple[dict[str, str], dict[str, str], str, str]:
    """kMandarin and kCantonese by character, and Unihan's version and date."""
    with zipfile.ZipFile(zip_path) as z:
        text = z.read("Unihan_Readings.txt").decode("utf-8")
    mandarin: dict[str, str] = {}
    cantonese: dict[str, str] = {}
    version = when = "?"
    for line in text.splitlines():
        if line.startswith("#"):
            m = re.match(r"# Unicode Version (\S+)", line)
            if m:
                version = m.group(1)
            m = re.match(r"# Date: (\d{4}-\d{2}-\d{2})", line)
            if m:
                when = m.group(1)
            continue
        if line.count("\t") != 2:
            continue
        cp, key, value = line.split("\t")
        if key == "kMandarin":
            mandarin[chr(int(cp[2:], 16))] = value
        elif key == "kCantonese":
            cantonese[chr(int(cp[2:], 16))] = value
    return mandarin, cantonese, version, when


def cedict_entries(path: Path) -> tuple[list[tuple[str, str, str]], str]:
    """(traditional, simplified, pinyin) per entry, and the licence block
    and counts from the file's header, as written there."""
    entries: list[tuple[str, str, str]] = []
    header: list[str] = []
    in_licence = False

    def nfc(s: str) -> str:
        return unicodedata.normalize("NFC", s)

    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#!"):
                if re.match(r"#! (entries|date|version|subversion)=", line):
                    header.append(line.rstrip("\n"))
                continue
            if line.startswith("#"):
                s = line.rstrip("\n")
                if s.startswith("# License"):
                    in_licence = True
                if in_licence:
                    header.append(s)
                if "Copyright (C)" in s:
                    in_licence = False
                continue
            trad, simp, rest = line.split(" ", 2)
            m = re.match(r"\[([^\]]*)\]", rest)
            if m:
                entries.append((nfc(trad), nfc(simp), m.group(1)))
    return entries, "\n".join(header)


def cccanto_entries(zips: tuple[Path, ...]) -> tuple[list[tuple[str, str, str]], str]:
    """(traditional, simplified, jyutping) per entry, and the licence lines
    of the two files' headers, as written there. Both files are in
    CC-CEDICT's format with the Jyutping after the pinyin in braces."""
    entries: list[tuple[str, str, str]] = []
    header: list[str] = []
    for zip_path in zips:
        with zipfile.ZipFile(zip_path) as z:
            name = next(n for n in z.namelist() if n.endswith(".txt"))
            text = z.read(name).decode("utf-8")
        take = False
        for line in text.splitlines():
            if line.startswith("#"):
                if line.startswith(("# CC-", "# Version", "# Copyright")):
                    header.append(line)
                    take = True
                elif take and line.startswith("# Distributed under"):
                    header.append(line)
                    take = False
                continue
            m = re.match(r"^(\S+)\s+(\S+)\s+\[[^\]]*\]\s+\{([^}]*)\}", line)
            if m:
                entries.append((unicodedata.normalize("NFC", m.group(1)), unicodedata.normalize("NFC", m.group(2)), m.group(3)))
    return entries, "\n".join(header)


# ---------------------------------------------------------------- words
def is_han(ch: str) -> bool:
    o = ord(ch)
    return (0x3400 <= o <= 0x4DBF        # Extension A
            or 0x4E00 <= o <= 0x9FFF     # unified ideographs
            or 0xF900 <= o <= 0xFAFF     # compatibility ideographs
            or 0x20000 <= o <= 0x323AF   # Extensions B to H and I, compatibility supplement
            or 0x3005 <= o <= 0x3007)    # 々 〇


def fill_word(w: str) -> bool:
    """Han characters, with a middle dot allowed between them."""
    return any(is_han(c) for c in w) and all(is_han(c) or c == "\u00b7" for c in w)


def without_tone(phones: str, lang: str) -> list[str]:
    if lang == "cmn":
        return [t for t in phones.split() if t not in ("1", "2", "3", "4", "5")]
    return [t for t in phones.split() if t != "\u207b" and t[0] not in "⁰¹²³⁴⁵⁶⁷⁸⁹"]


def syllable_count(phones: str, lang: str) -> int:
    """The syllables of a lexicon row. cmn writes a tone digit after each;
    yue a tone superscript, or two, and a changed tone after a ⁻ that
    belongs to the same syllable."""
    toks = phones.split()
    if lang == "cmn":
        return sum(t in ("1", "2", "3", "4", "5") for t in toks)
    return sum(1 for i, t in enumerate(toks)
               if t[0] in "⁰¹²³⁴⁵⁶⁷⁸⁹" and (i == 0 or (toks[i - 1][0] not in "⁰¹²³⁴⁵⁶⁷⁸⁹" and toks[i - 1] != "\u207b")))


def tone_count(phones: str) -> int:
    return syllable_count(phones, "cmn")


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


# ---------------------------------------------------------------- conversion
def read_unihan(conv, parse, values: dict[str, str]) -> tuple[dict[str, str], dict[str, list[str]], Counter]:
    """The reading of every character that converts, and every reading
    that converts per character (a character with two takes the first).
    Characters are keyed as merge_sources.py keys words, in NFC: a
    compatibility ideograph then lands on its unified form, where the
    lexicon usually has it already."""
    rows: dict[str, str] = {}
    every: dict[str, list[str]] = defaultdict(list)
    fail: Counter[str] = Counter()
    for ch, value in values.items():
        for reading in value.split():
            syls: Syllables | None = parse(reading)
            if not syls:
                fail[f"unreadable: {reading}"] += 1
                continue
            ipa = conv.convert(syls)
            if ipa is None:
                fail["unknown syllable"] += 1
            else:
                every[unicodedata.normalize("NFC", ch)].append(ipa)
                if len(syls) > 1:
                    fail["readings of more than one syllable (compound characters)"] += 1
        if unicodedata.normalize("NFC", ch) != ch:
            fail["compatibility ideographs, keyed as their unified form"] += 1
    for key, ipas in every.items():
        rows.setdefault(key, ipas[0])
    for ch in values:
        if unicodedata.normalize("NFC", ch) not in every:
            fail["no reading converts"] += 1
    return rows, every, fail


def tone_behind_in(mandarin: dict[str, str], cmn: Cmn) -> object:
    """For build_chinese_readings: the tone a character carries when it is not
    neutral, from Unihan's reading of it. Gives the converter the tone
    behind a neutral-tone syllable whose base has several readings (個)."""
    cache: dict[str, str | None] = {}

    def tone(word: str, i: int) -> str | None:
        ch = word[i]
        if ch not in cache:
            syls = cmn.parse_marked(mandarin[ch], whole_tokens=True) if ch in mandarin else None
            cache[ch] = syls[0][1] if syls and len(syls) == 1 else None
        return cache[ch]
    return tone


def read_words(conv, base: dict[str, str], unihan_rows: dict[str, str], entries: list[tuple[str, str, str]],
               lang: str, tone_behind=None, spoken: bool = False) -> tuple[dict[str, str], dict[str, list[str]], Counter]:
    """New words from a dictionary source, and every converted reading per
    spelling. The reading of an entry is taken as it stands, except that
    with `spoken` 一 and 不 take their spoken tones (Mandarin)."""
    rows: dict[str, str] = {}
    every: dict[str, list[str]] = defaultdict(list)
    n: Counter[str] = Counter()
    for trad, simp, reading in entries:
        syls = conv.parse_numbered(reading) if lang == "cmn" else conv.parse(reading)
        if syls and spoken:
            syls = conv.spoken_tones(syls, trad, (lambda i: tone_behind(trad, i)) if tone_behind else None)
        ipa = conv.convert(syls) if syls else None
        if ipa is None:
            n["entries that do not convert"] += 1
            continue
        n["entries converted"] += 1
        every[trad].append(ipa)
        every[simp].append(ipa)
        if not (fill_word(trad) and fill_word(simp)):
            n["entries left out: not Han words"] += 1
            continue
        if len(trad) == 1 and len(simp) == 1:
            for form in (trad, simp):
                if form not in base and form not in unihan_rows and form not in rows:
                    rows[form] = ipa                      # only where Unihan has no reading
                    n["single characters Unihan does not read"] += 1
            continue
        if trad in base or simp in base:
            n["entries with one spelling in the lexicon"] += 1
        else:
            n["entries new in both spellings"] += 1
        for form, sibling in ((trad, simp), (simp, trad)):
            if form == sibling or form in base or form in rows:
                continue
            if sibling in base and syllable_count(base[sibling], lang) == syllable_count(ipa, lang):
                rows[form] = base[sibling]                # the other spelling of a word we have
                n["rows taking the lexicon reading"] += 1
            elif sibling in base:
                rows[form] = ipa                          # same spelling, not the same word
                n["rows of another word that shares a spelling"] += 1
            else:
                rows[form] = ipa
                n["rows of words new in both spellings"] += 1
    return rows, every, n


# ---------------------------------------------------------------- measuring
def agreement(base: dict[str, str], readings: dict[str, list[str]], lang: str) -> dict[str, int]:
    """How a source's converted readings compare with the lexicon, on the
    words the lexicon already has. A word counts as identical when any of
    its readings is the lexicon's row, and as the same sounds when any
    matches once the tones are removed."""
    n = identical = same_sounds = 0
    for w, ipas in readings.items():
        ref = base.get(w)
        if ref is None:
            continue
        n += 1
        if ref in ipas:
            identical += 1
        elif any(without_tone(x, lang) == without_tone(ref, lang) for x in ipas):
            same_sounds += 1
    return {"words": n, "identical": identical, "same_sounds_other_tone": same_sounds}


def wiktionary_readings(path: Path) -> dict[str, tuple[list[str], list[str]]] | None:
    """Every pinyin and every Jyutping reading Wiktionary gives, per word
    (extract_kaikki.py). None when the extraction has not been run."""
    if not path.is_file():
        return None
    out: dict[str, tuple[list[str], list[str]]] = {}
    for line in path.open(encoding="utf-8"):
        w, pin, jut = line.rstrip("\n").split("\t")
        out[w] = ([x for x in pin.split(";") if x], [x for x in jut.split(";") if x])
    return out


def cross_check(base: dict[str, str], every: dict[str, list[str]], wiki, which: int, to_ipa) -> dict[str, int] | None:
    """For the words where a source's readings differ from the lexicon's row:
    is its reading one Wiktionary also lists for the word, and is the
    lexicon's row one it lists today? A reading Wiktionary also lists is a
    matter of choice between readings; one it does not list is not."""
    if wiki is None:
        return None
    c: Counter[str] = Counter()
    for w, ipas in every.items():
        ref = base.get(w)
        if ref is None or ref in ipas:
            continue
        listed = {x for x in map(to_ipa, wiki.get(w, ([], []))[which]) if x}
        c["words where the reading differs"] += 1
        c["reading Wiktionary also lists"] += any(x in listed for x in ipas)
        c["lexicon row Wiktionary also lists"] += ref in listed
        c["lexicon row Wiktionary no longer lists"] += bool(listed) and ref not in listed
    return dict(c)


def syllables_of(phones: str) -> list[list[str]]:
    """A lexicon row of staging/cmn split at its tone digits."""
    out: list[list[str]] = []
    cur: list[str] = []
    for tok in phones.split():
        cur.append(tok)
        if tok in ("1", "2", "3", "4", "5"):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def tone_change_in_lexicon(base: dict[str, str], pairs: Path, cmn: Cmn) -> dict[str, dict[str, int]] | None:
    """How the lexicon itself writes 一 and 不, by the tone that follows.
    The characters are identified in the word: by pinyin syllable the
    count would also take 意, 布, 醫 and every other yi and bu. The place
    of each is taken from Wiktionary's pinyin for the word (kaikki_cmn.tsv)."""
    if not pairs.is_file():
        return None
    keys = {"一": ("yi", "1"), "不": ("bu", "4")}
    out: dict[str, dict[str, int]] = {}
    seen = set()
    for line in pairs.open(encoding="utf-8"):
        w, rom, _ipa = line.rstrip("\n").split("\t")
        lex = base.get(w)
        syls = cmn.parse_marked(rom) if lex else None
        if not syls or (w, rom) in seen or len(syls) != len(w):
            continue
        seen.add((w, rom))
        lx = syllables_of(lex)
        if len(lx) != len(syls):
            continue
        for i, (b, t) in enumerate(syls[:-1]):
            if w[i] in keys and (b, t) == keys[w[i]] and syls[i + 1][1] != "5" and lx[i][-1] in ("1", "2", "3", "4", "5"):
                cls = "before a fourth tone" if syls[i + 1][1] == "4" else "before another tone"
                rule_tone = "2" if syls[i + 1][1] == "4" else "4"
                name = f"{w[i]} {cls}"
                out.setdefault(name, {"as the rule says": 0, "otherwise": 0})
                out[name]["as the rule says" if lx[i][-1] == rule_tone else "otherwise"] += 1
    return out or None


def cedict_tone_rule_effect(base: dict[str, str], entries: list[tuple[str, str, str]], cmn: Cmn, tone_behind=None) -> dict[str, int]:
    """What spoken_tones does to CC-CEDICT's readings, against the lexicon:
    words made to agree, words made to disagree."""
    plain: dict[str, list[str]] = defaultdict(list)
    spoken: dict[str, list[str]] = defaultdict(list)
    for trad, _simp, pinyin in entries:
        syls = cmn.parse_numbered(pinyin)
        if not syls:
            continue
        a = cmn.convert(syls)
        b = cmn.convert(cmn.spoken_tones(syls, trad, (lambda i: tone_behind(trad, i)) if tone_behind else None))
        for form in (trad, _simp):
            if a:
                plain[form].append(a)
            if b:
                spoken[form].append(b)
    fixed = broken = 0
    for w, lex in base.items():
        was, now = lex in plain.get(w, ()), lex in spoken.get(w, ())
        fixed += now and not was
        broken += was and not now
    return {"words made to agree": fixed, "words made to disagree": broken}


def single_characters_both_sources(base: dict[str, str], u_every: dict[str, list[str]],
                                   cedict_singles: dict[str, list[str]]) -> dict[str, int]:
    """Unihan and CC-CEDICT compared on the single characters both read."""
    chars = [ch for ch in base if len(ch) == 1 and ch in u_every and ch in cedict_singles]
    differ = [ch for ch in chars if u_every[ch][0] != cedict_singles[ch][0]]
    return {
        "characters": len(chars),
        "unihan_identical": sum(base[ch] == u_every[ch][0] for ch in chars),
        "cedict_first_entry_identical": sum(base[ch] == cedict_singles[ch][0] for ch in chars),
        "where_they_agree": len(chars) - len(differ),
        "where_they_differ": len(differ),
        "unihan_identical_where_they_differ": sum(base[ch] == u_every[ch][0] for ch in differ),
        "cedict_identical_where_they_differ": sum(base[ch] == cedict_singles[ch][0] for ch in differ),
    }


def against_test_split(corpus: Path, lang: str, readings: dict[str, str]) -> dict[str, object] | None:
    """Unihan's readings for the single characters of the corpus's test
    split. Those characters are in the lexicon, so this is the same
    population as the agreement figure on a 1% sample; it is kept because
    it is the ceiling for any system that reads characters systematically
    when it is scored against this test split. None without a corpus."""
    test = corpus / "g2p.test.tsv"
    if not test.is_file():
        return None
    n = identical = same_sounds = 0
    for line in test.open(encoding="utf-8"):
        row_lang, word, phones = line.rstrip("\n").split("\t")
        if row_lang == lang and len(word) == 1 and word in readings:
            n += 1
            if readings[word] == phones:
                identical += 1
            elif without_tone(readings[word], lang) == without_tone(phones, lang):
                same_sounds += 1
    meta = json.loads((corpus / "meta.json").read_text(encoding="utf-8")) if (corpus / "meta.json").is_file() else {}
    return {"test": str(test.relative_to(REPO)) if test.is_relative_to(REPO) else test.name, "seed": meta.get("seed"),
            "single_characters": n, "identical": identical, "same_sounds_other_tone": same_sounds}


def measured(agree: dict[str, int]) -> str:
    n, same, sounds = agree["words"], agree["identical"], agree["same_sounds_other_tone"]
    return (f"{same:,} of {n:,} identical ({pct(same, n)}); {sounds:,} more with the same sounds and "
            f"another tone ({pct(same + sounds, n)} together).")


def differed(check: dict[str, int] | None, thing: str) -> str:
    """The cross-check as a sentence, when it could be made."""
    if not check:
        return ""
    n, listed, gone = (check["words where the reading differs"], check["reading Wiktionary also lists"],
                       check["lexicon row Wiktionary no longer lists"])
    return (f"Of the {n:,} that differ, {listed:,} carry a reading Wiktionary also lists for the {thing}; "
            f"{n - listed:,} carry one it does not. ({gone:,} lexicon rows are not among Wiktionary's current readings.)")


# ---------------------------------------------------------------- writing
def wrap(text: str, indent: str = "") -> str:
    """A sentence for a provenance file: one paragraph, at most 98 characters a line."""
    return textwrap.fill(" ".join(text.split()), width=98, initial_indent=indent, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def write_rows(path: Path, rows: dict[str, str]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for w in sorted(rows):
            f.write(f"{w}\t{rows[w]}\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-fetch", action="store_true", help="use runs-chinese/raw only")
    ap.add_argument("--accept-new", action="store_true", help="use a source whose sha256 is not the pinned one")
    ap.add_argument("--dry-run", action="store_true", help="measure and report; write nothing")
    ap.add_argument("--out", type=Path, help="write under this directory instead of staging/ (to inspect a run)")
    args = ap.parse_args()

    unihan_zip, unihan_sha = ensure("Unihan.zip", UNIHAN_URL, args)
    cedict_gz, cedict_sha = ensure("cedict_1_0_ts_utf-8_mdbg.txt.gz", CEDICT_URL, args)
    readings_zip, readings_sha = ensure("cccedict-canto-readings-150923.zip", CCCANTO_READINGS_URL, args)
    cccanto_zip, cccanto_sha = ensure("cccanto-170202.zip", CCCANTO_URL, args)
    mandarin, cantonese, u_version, u_date = unihan_readings(unihan_zip)
    entries, cedict_header = cedict_entries(cedict_gz)
    cccanto, cccanto_header = cccanto_entries((readings_zip, cccanto_zip))
    learned = json.loads((TABLES / "learned.json").read_text(encoding="utf-8"))
    wiki = wiktionary_readings(RAW / "kaikki_words.tsv")
    cmn, yue = Cmn(), Yue()
    today = date.today().isoformat()

    # the word-level source of each language
    word_source = {
        "cmn": dict(name="cedict", label="CC-CEDICT", entries=entries, header=cedict_header, url=CEDICT_URL, sha=cedict_sha,
                    licence="CC BY-SA 4.0", spoken=True,
                    what="CC-CEDICT, a community-maintained free Chinese-English dictionary, published by MDBG"),
        "yue": dict(name="cccanto", label="CC-Canto", entries=cccanto, header=cccanto_header,
                    url=f"{CCCANTO_READINGS_URL} and {CCCANTO_URL}", sha=f"{readings_sha} and {cccanto_sha}",
                    licence="CC BY-SA 3.0", spoken=False,
                    what="CC-Canto, Pleco Software's Cantonese readings for CC-CEDICT (version 2015-09-23) and\n"
                         "       its Cantonese-English dictionary (version 2017-02-02), cccanto.org"),
    }

    def how(lang: str, script: str) -> str:
        info = learned[lang]
        return (f"Conversion: scripts/chinese_readings/zh2ipa.py, whose syllable tables were learned from\n"
                f"  kaikki.org's extraction of the English Wiktionary (dump sha256 {learned['dump']['sha256'][:16]}...):\n"
                f"  {info['aligned']:,} aligned {script}-IPA pairs gave {info['keys']:,} syllable-and-tone keys. "
                f"The IPA is in the\n  notation of staging/{lang}.")

    def cmn_ipa(reading: str) -> str | None:
        syls = cmn.parse_marked(reading)
        return cmn.convert(syls) if syls else None

    def yue_ipa(reading: str) -> str | None:
        syls = yue.parse(reading)
        return yue.convert(syls) if syls else None

    audit: dict[str, object] = {
        "date": today,
        "sources": {
            "unihan": {"url": UNIHAN_URL, "sha256": unihan_sha, "version": u_version, "dated": u_date,
                       "kMandarin": len(mandarin), "kCantonese": len(cantonese),
                       "licence": "Unicode License V3", "licence_url": UNIHAN_LICENSE_URL},
            "cedict": {"url": CEDICT_URL, "sha256": cedict_sha, "entries": len(entries),
                       "licence": "CC BY-SA 4.0", "header": cedict_header.splitlines()},
            "cccanto": {"url": [CCCANTO_READINGS_URL, CCCANTO_URL], "sha256": [readings_sha, cccanto_sha],
                        "entries": len(cccanto), "licence": "CC BY-SA 3.0", "header": cccanto_header.splitlines()},
        },
        "tables": {k: v for k, v in learned.items() if k != "dump"},
        "wiktionary_cross_check": "made" if wiki else "not made (runs-chinese/raw/kaikki_words.tsv absent)",
    }

    unlisted: dict[str, tuple[int, int]] = {}
    for lang, conv, parse, to_ipa, which, field, values, script in (
            ("cmn", cmn, partial(cmn.parse_marked, whole_tokens=True), cmn_ipa, 0, "kMandarin", mandarin, "pinyin"),
            ("yue", yue, yue.parse, yue_ipa, 1, "kCantonese", cantonese, "jyutping")):
        base = merge_sources.base_lexicon(REPO / "staging" / lang)
        singles = sum(len(w) == 1 for w in base)
        u_rows, u_every, u_fail = read_unihan(conv, parse, values)
        u_new = {ch: p for ch, p in u_rows.items() if ch not in base}
        u_agree = agreement(base, u_every, lang)
        u_cross = cross_check(base, u_every, wiki, which, to_ipa)
        u_test = against_test_split(REPO / "corpus", lang, u_rows)
        u_converted = sum(1 for ch in values if unicodedata.normalize("NFC", ch) in u_every)
        n_not = len(values) - u_converted
        audit[lang] = {"lexicon_without_fill": {"words": len(base), "single_characters": singles},
                       "unihan": {"field": field, "characters_with_a_reading": len(values),
                                  "converted": u_converted, "not_converted": n_not, "spellings": len(u_rows), "failures": dict(u_fail),
                                  "new": len(u_new), "already_in_lexicon": len(u_rows) - len(u_new),
                                  "against_lexicon": u_agree, "against_wiktionary": u_cross,
                                  "against_test_split": u_test}}
        print(f"{lang}: lexicon {len(base):,} words, {singles:,} single characters")
        print(f"  Unihan {field}: {len(values):,} characters, {u_converted:,} convert, {n_not:,} do not; "
              f"{len(u_new):,} new spellings, {len(u_rows) - len(u_new):,} already in the lexicon")
        print(f"    against the lexicon: {measured(u_agree)}")
        if u_cross:
            print(f"    {differed(u_cross, 'character')}")

        # the word-level source
        ws = word_source[lang]
        behind = tone_behind_in(mandarin, cmn) if lang == "cmn" else None
        w_rows, w_every, c_n = read_words(conv, base, u_rows, ws["entries"], lang, behind, ws["spoken"])
        c_agree = agreement(base, w_every, lang)
        c_cross = cross_check(base, w_every, wiki, which, to_ipa)
        audit[lang][ws["name"]] = {"entries": len(ws["entries"]), "converted": c_n["entries converted"],
                                   "not_converted": c_n["entries that do not convert"], "new_rows": len(w_rows),
                                   "what": dict(c_n), "against_lexicon": c_agree, "against_wiktionary": c_cross}
        print(f"  {ws['label']}: {len(ws['entries']):,} entries, {c_n['entries converted']:,} convert; {len(w_rows):,} new rows: "
              f"{c_n['rows taking the lexicon reading']:,} the other spelling of a word the lexicon has "
              f"(they take its reading), {c_n['rows of words new in both spellings']:,} of words new in both spellings, "
              f"{c_n['rows of another word that shares a spelling']:,} that share a spelling with another word, "
              f"{c_n['single characters Unihan does not read']:,} single characters Unihan does not read")
        print(f"    against the lexicon: {measured(c_agree)}")
        if c_cross:
            print(f"    {differed(c_cross, 'word')}")

        both = tally = rule_effect = None
        cedict_singles: dict[str, list[str]] = defaultdict(list)
        if lang == "cmn":
            for trad, simp, pinyin in entries:
                syls = cmn.parse_numbered(pinyin) if len(trad) == 1 and len(simp) == 1 else None
                ipa = cmn.convert(syls) if syls else None
                if ipa:
                    for form in (trad, simp):
                        cedict_singles[form].append(ipa)
            both = single_characters_both_sources(base, u_every, cedict_singles)
            tally = tone_change_in_lexicon(base, RAW / "kaikki_cmn.tsv", cmn)
            rule_effect = cedict_tone_rule_effect(base, entries, cmn, behind)
            audit[lang]["cedict"].update(single_characters_both_sources=both, lexicon_writes_yi_bu=tally,
                                         spoken_tone_rule_against_lexicon=rule_effect)
            print(f"    single characters both read: {both['characters']:,}; Unihan identical {both['unihan_identical']:,}, "
                  f"CC-CEDICT {both['cedict_first_entry_identical']:,}; where they differ, {both['where_they_differ']:,}: "
                  f"Unihan {both['unihan_identical_where_they_differ']:,}, CC-CEDICT {both['cedict_identical_where_they_differ']:,}")

        if args.dry_run:
            continue

        d = (args.out or REPO / "staging") / lang
        d.mkdir(parents=True, exist_ok=True)
        u_unreadable = sum(v for k, v in u_fail.items() if k.startswith("unreadable"))
        lines = [
            f"{'Mandarin' if lang == 'cmn' else 'Cantonese'} readings for the single characters that staging/{lang} did not have.",
            f"Source: Unihan database, Unihan_Readings.txt, field {field}",
            f"  {UNIHAN_URL}",
            f"  Unicode {u_version}, dated {u_date}; sha256 of the zip {unihan_sha}",
            f"  licence: Unicode License V3, in LICENSE.unihan ({UNIHAN_LICENSE_URL})",
            wrap(f"Readings: {len(values):,} characters have {field}; {u_converted:,} convert and {n_not:,} do not "
                 f"({u_fail['unknown syllable']} readings use a syllable the tables have never seen and {u_unreadable} could not be "
                 f"read as {script}). Compound characters, read as two syllables: {u_fail['readings of more than one syllable (compound characters)']}. "
                 f"Compatibility ideographs, written in their unified form as the lexicon writes them: "
                 f"{u_fail['compatibility ideographs, keyed as their unified form']}. That leaves {len(u_rows):,} distinct "
                 f"spellings. A character with two readings takes the first that converts."),
            wrap(f"This file holds the {len(u_new):,} characters the lexicon did not have; "
                 f"{len(u_rows) - len(u_new):,} were already there and are not repeated."),
            how(lang, script),
            wrap(f"Measured against the lexicon, on the {u_agree['words']:,} of its characters that Unihan also reads: {measured(u_agree)}"),
        ]
        if u_cross:
            lines.append(wrap(differed(u_cross, "character")))
            unlisted[lang] = (u_cross["words where the reading differs"] - u_cross["reading Wiktionary also lists"],
                              u_agree["words"])
        lines.append(wrap("A reading here is one reading of the character, not always the one a given word needs."))
        if u_test:
            lines.append(wrap(f"On the {u_test['single_characters']} single characters of the current test split "
                              f"({u_test['test']}, seed {u_test['seed']}), Unihan's reading is the reference for "
                              f"{u_test['identical']} ({pct(u_test['identical'], u_test['single_characters'])}) and has the "
                              f"same sounds for {u_test['same_sounds_other_tone']} more: a ceiling for any system that reads "
                              "characters systematically, when scored against that split."))
        if lang == "yue":
            changed = sum("\u207b" in p for p in base.values())
            lines.append(wrap(f"Changed tones are not written: Unihan has none, and {pct(changed, len(base))} of the lexicon "
                              f"rows carry one ({changed:,})."))
            if u_cross:
                here, words = unlisted["yue"]
                there, other_words = unlisted["cmn"]
                lines.append(wrap(f"Cantonese is the weaker of the two. Unihan's reading is one Wiktionary does not list for "
                                  f"{here:,} of the {words:,} characters the lexicon has; for Mandarin, {there:,} of {other_words:,}. "
                                  "In a sample these were other readings dictionaries give the character (a literary reading "
                                  "against a colloquial one: 蝙 bin1 against bin2), not slips; they have not been checked one by one."))
        lines += [
            "Format: word <TAB> phones, sorted by word. A fill for merge_sources.py: it never replaces a lexicon row.",
            f"Built {today} by scripts/build_chinese_readings.py.",
        ]
        write_rows(d / "unihan.tsv", u_new)
        (d / "unihan.PROVENANCE.txt").write_text("\n".join(x for x in lines if x) + "\n", encoding="utf-8")
        (d / "LICENSE.unihan").write_text(UNICODE_LICENSE, encoding="utf-8")

        lines = [
            f"{'Mandarin' if lang == 'cmn' else 'Cantonese'} readings for the words that staging/{lang} did not have, in both spellings.",
            f"Source: {ws['what']}",
            f"  {ws['url']}",
            f"  sha256 of the {'file' if lang == 'cmn' else 'files'} {ws['sha']}",
            f"  licence: {ws['licence']}; the licence lines of the {'file' if lang == 'cmn' else 'files'}' headers are kept in LICENSE.{ws['name']}",
            wrap(f"Readings: {len(ws['entries']):,} entries; {c_n['entries converted']:,} convert and "
                 f"{c_n['entries that do not convert']:,} do not (readings that are not plain syllables: Latin letters, "
                 f"alternative readings). {c_n['entries left out: not Han words']} entries are not Han words (digits, Latin letters) and are left out."),
            wrap(f"This file holds {len(w_rows):,} rows:"),
            wrap(f"{c_n['rows taking the lexicon reading']:,} are the other spelling of a word the lexicon has. They take the "
                 f"lexicon's reading, so that the two spellings of one word are pronounced alike. {c_n['rows of another word that shares a spelling']} "
                 f"more share a spelling with a different word and keep the source's reading.", "    "),
            wrap(f"{c_n['rows of words new in both spellings']:,} are rows of {c_n['entries new in both spellings']:,} words new in "
                 f"both spellings, each with the reading of its entry.", "    "),
            wrap(f"{c_n['single characters Unihan does not read']} are single characters that Unihan has no reading for.", "    "),
            wrap("Where the source gives a word several readings, the first entry in the file wins."),
            how(lang, script),
            wrap(f"Measured against the lexicon, on the {c_agree['words']:,} words it already has: {measured(c_agree)}"),
        ]
        if c_cross:
            lines.append(wrap(differed(c_cross, "word")))
        if lang == "yue":
            lines.append(wrap("A single character takes Unihan's reading first; this source supplies one only where Unihan has "
                              "none. Changed tones are not written: the source has none, and 3.9% of the lexicon rows carry one."))
        if lang == "cmn":
            said = [f"{name}: as the rule says in {counts['as the rule says']:,}, otherwise in {counts['otherwise']:,}"
                    for name, counts in (tally or {}).items()]
            lines += [
                wrap("一 and 不 take their spoken tones in these words: 一 is second tone before a fourth tone and fourth "
                     "tone before any other, 不 second tone before a fourth tone, except in numbers and dates. "
                     "CC-CEDICT writes citation tones. The lexicon holds the spoken form for the third-tone change "
                     "everywhere, and for these two as a rule with exceptions (dates, a 一 that belongs to the word "
                     "before it, and some slips of Wiktionary's)."),
                wrap("The lexicon itself: " + "; ".join(said) + ".") if said else "",
                wrap(f"Applied to CC-CEDICT's readings, the rule makes {rule_effect['words made to agree']:,} more words "
                     f"agree with the lexicon and {rule_effect['words made to disagree']:,} disagree."),
                wrap(f"A single character takes Unihan's reading first. On the {both['characters']:,} characters both sources read, "
                     f"Unihan's is the lexicon's in {pct(both['unihan_identical'], both['characters'])} against "
                     f"{pct(both['cedict_first_entry_identical'], both['characters'])} for CC-CEDICT's first entry, and where the two "
                     f"differ ({both['where_they_differ']:,} characters) in "
                     f"{pct(both['unihan_identical_where_they_differ'], both['where_they_differ'])} against "
                     f"{pct(both['cedict_identical_where_they_differ'], both['where_they_differ'])}."),
            ]
        lines += [
            "Format: word <TAB> phones, sorted by word. A fill for merge_sources.py: it never replaces a lexicon row.",
            f"Built {today} by scripts/build_chinese_readings.py.",
        ]
        write_rows(d / f"{ws['name']}.tsv", w_rows)
        (d / f"{ws['name']}.PROVENANCE.txt").write_text("\n".join(x for x in lines if x) + "\n", encoding="utf-8")
        (d / f"LICENSE.{ws['name']}").write_text("\n".join(ws["header"].splitlines()) + "\n", encoding="utf-8")

    if args.dry_run:
        return 0
    if not args.out:
        AUDIT.write_text(json.dumps(audit, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {AUDIT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
