#!/usr/bin/env python3
"""English by accent: US and UK rebuilt, then every accent Wiktionary records.

  python3 scripts/build_english_accents.py                   # every accent below
  python3 scripts/build_english_accents.py --accents eng-UK  # one or more
  python3 scripts/build_english_accents.py --report          # count, write nothing
  python3 scripts/test_english_accents.py                   # the rules, on fixed cases

Writes, into staging/<tag>/, the Wiktionary rows (kaikki.tsv) and every
other source converted into the same notation (gruut.in-kaikki.tsv,
wikipron.in-kaikki.tsv), then runs merge_sources.py. Each folder also gets
english-accents.json: how many rows came from where. The sources are
kaikki's English dump (runs-onboard/dumps/English.jsonl, downloaded by
scripts/onboard_language.py), gruut's lexicon (staging/en/gruut.tsv) and
the old British scrape (staging/eng-UK/wikipron.tsv). docs/english-accents.md
says why each choice was made; the numbers it quotes come from --report.

Why
  English scored worst of every language in the first evaluations. The
  lexicons were the cause. `eng` was gruut's American rows behind a
  WikiPron fill that a lost conversion had corrupted (windiness as
  "w ˈaɪ ɪ n d ɪ n ə s"); `eng-UK` had no stress mark in it; and more than
  half of both rested on pronunciations Wiktionary never labelled for any
  accent, since 72,082 words sit in both of WikiPron's "UK" and "US" files.

Sources, in the order they win a word
  eng-US  gruut's en-US lexicon, 2.0.0 from PyPI: one dictionary, one
          convention. On the guesser's holdout its rows alone score 63.9%
          exact where Wiktionary's American rows alone score 40.5%, and
          gruut first beats Wiktionary first on the whole lexicon (55.0%
          against 53.4%). It is also the rule for every other gruut language.
          Then Wiktionary's US-labelled IPA (General-American, US)
          Then Wiktionary's unlabelled IPA, when its notation is American or
          accent-neutral
  eng-UK  Wiktionary's UK-labelled IPA (Received-Pronunciation, UK)
          unlabelled IPA whose notation is British or accent-neutral
          for a British row with several syllables and no mark, the stress
          of the American row by syllable position
          the old WikiPron rows that nothing above yields: wikipron.tsv
          (the words of the old lexicon left without a row, and why:
          without-a-row.txt)
  others  Wiktionary's IPA labelled for that accent, and nothing else.
          Each keeps its own notation: that of Australia is another
          phonemic analysis, not British symbols under other names, and no
          Piper voice exists to fold it onto.

For eng-US gruut wins every word it has. Otherwise a spelling's entries
are taken in Wiktionary's order, ordinary words before names, letters and
the like, and the first entry that yields a row wins (a is the article,
not the pronoun). Within an entry: a form noted "strong" or "stressed"
first, so that a function word keeps its citation form (you is j ˈ u);
then phonemic before narrow, labelled for nothing beyond US and UK before
the rest, no note before a note. An article is the exception and keeps
its weak form (the is ð ə). Every form is tried until one reads cleanly.
A pronunciation of a letter's name or of a phoneme is never taken for the
word's. A form that gives a range (~) is left alone. A combining form
(-ism, ecto-) is not a word.

Notation decides an unlabelled pronunciation
  Wiktionary's largest group of English pronunciations carries no accent
  label. One is admitted only by its notation. British signs: ɒ, əʊ, ɑː,
  ɔː, ɜː, a centring diphthong. American: ɝ, ɚ, oʊ, a short ɑ, an r after a
  vowel with none after it; an optional schwa after an r and an optional r
  are no sign. On the labelled entries the test contradicts the label in
  2.1% of the US-labelled (1,186 of 56,415) and 0.2% of the UK-labelled
  (109 of 57,462): editors' slips, a US form written with ɒ. A labelled
  form written in the other accent's vowels is passed over for the same
  reason, and the word takes its next source; an r after a vowel is not
  held against a labelled form, since RP is written with a linking r.

One notation, for every English row from every source
  - a stress mark is a token of its own, directly before the stressed
    vowel. Wiktionary puts it before the syllable and gruut glues it to
    the vowel; the mark can always be moved to the vowel, never reliably
    to the syllable (the onset is not marked).
  - primary stress only. Wiktionary's editors mark the secondary one in
    one form of a word and not in the next, and the merged.tsv that every
    model has trained on already dropped it.
  - a diphthong is two tokens. Wiktionary's non-syllabic mark carries no
    contrast in English and gruut's eɪ is what Wiktionary writes e ɪ.
  - one syllable and no mark takes the mark, unless its vowel is ə alone:
    Wiktionary leaves it off 2,185 British and 2,449 American
    monosyllables (cat, book, wood) that gruut stresses.
  - an optional (ɹ) is read by the accent: said in the rhotic ones, not
    in the others. Every other optional part is said.
  - r for ɹ, g for ɡ, ɫ for l; a syllabic consonant is ə and the
    consonant (button), as gruut and most of Wiktionary write it.
  - the American rows: no length (ɑː, ɔː, iː, uː, ɜː: General American has
    no phonemic length), a flap is t, and the NURSE vowel is ɚ stressed or
    not (ɝ, ɜ ɹ, ə ɹ all become it): the stress mark before the vowel says
    which, as in gruut, and Piper's lessac and ryan voices have no ɝ. The
    same for Canada, which shares the notation. The British rows: ɛː, ɪː,
    ʊː become the centring diphthongs Wiktionary writes nine times in ten,
    a stressed əː becomes ɜː.
  - the American and the British rows may use English phonemes only
    (US_PHONEMES, UK_PHONEMES). A row with a French nasal vowel or a
    palatalised consonant is a foreign or a narrow transcription, and is
    not used. The other accents keep a symbol that occurs at least
    ACCENT_MIN_COUNT times in their own rows, and drop a row with a rarer one.

Stress carried over from the American row
  A British row with several syllables and no mark takes the stress of the
  American row for the word when both have the same number of syllables.
  Measured on the words Wiktionary labels in both accents, the primary
  falls on the same syllable in 97.1%. The others are real differences
  (dictator, formidable, marzipan, croquet), so such rows are counted
  apart in the report.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import harvest_kaikki as hk  # noqa: E402  (segment: the corpus's token segmentation)
from onboard_language import LICENSE, download, word_ok  # noqa: E402

DUMP_NAME = "English"
DUMP_URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl"
# the dump the committed lexicons came from (kaikki's file of 2026-10-30)
DUMP_SHA256 = "ce2b80e5ad1132f14cedd2f531a606e1f0c6aeab422d50515e88db13a16a59a7"
GRUUT = "staging/en/gruut.tsv"            # core gruut 2.0.0's en-us lexicon
OLD_UK = "staging/eng-UK/wikipron.tsv"    # the British lexicon until now

PRIMARY, SECONDARY = "ˈ", "ˌ"
NONSYLLABIC, SYLLABIC, ASPIRATED = "\u032f", "\u0329", "ʰ"
BREAKS = re.compile(r"[/\[\].|‖‿…⁓~]")
BREAK_CHARS = "…⁓‿-–—~|‖"
AMBIGUOUS = re.compile(r"[~|‖]")
VOWELS = set("aeiouyæɑɒɔʌɤɯɪʏʊøœɵɶɘəɜɞɐɨʉɚɝɛ")
# tone letters on Singlish entries: not part of the accent's phonemes
TONES = set("˥˦˧˨˩˭")
CONSONANTS = set("pbtdkɡfvθðszʃʒhmnŋlɹwjxʍ") | {"d͡ʒ", "t͡ʃ"}
US_PHONEMES = CONSONANTS | set("ɪieaoʊuɛæɑɔʌəɚ") | {PRIMARY}
UK_PHONEMES = CONSONANTS | set("ɪieaʊuɛæɑɒɔʌə") | {"iː", "uː", "ɑː", "ɔː", "ɜː"} | {PRIMARY}
ACCENT_MIN_COUNT = 3
MAIN = {"General-American", "US", "Received-Pronunciation", "UK"}   # the labels that say US or UK and nothing more
# labels that make a pronunciation one the lexicon does not want
REJECTED = {"obsolete", "archaic", "nonstandard", "proscribed", "misspelling", "dated",
            "hypercorrect", "pronunciation-spelling", "historical"}
# pronunciations of a letter's name or of a phoneme, not of a word
NOT_THE_WORD = {"letter", "name", "phoneme", "character"}
# "unstressed" says of a function word's weak form what the lexicon wants to hear
NEUTRAL = {"unstressed"}
# an entry that is not a word at all: never a row
AFFIX = {"prefix", "suffix", "affix", "infix", "interfix", "circumfix", "combining form"}
# entries that are not ordinary words: behind the others when a spelling has several
NOT_A_WORD = {"letter", "character", "symbol", "punct", "name", "romanization"}
STRONG = re.compile(r"strong|stressed", re.I)
MAX_WORD_CHARS, MAX_PHONE_TOKENS = 40, 60      # the corpus builder's limits (build_corpus.py)

ACCENTS: dict[str, dict] = {
    "eng-US": {"name": "English (US)", "bcp47": "en-US", "variety": "General American",
               "labels": {"General-American", "US"}, "rhotic": True, "unlabelled": "us"},
    "eng-UK": {"name": "English (UK)", "bcp47": "en-GB", "variety": "British (Received Pronunciation)",
               # England and Southern-England are what Wiktionary labels the standard British
               # pronunciation with in some entries (card, become); Northern-England and
               # Northumbria are other accents and are not taken
               "labels": {"Received-Pronunciation", "UK", "England", "Southern-England"}, "rhotic": False, "unlabelled": "uk"},
    "eng-AU": {"name": "English (Australia)", "bcp47": "en-AU", "variety": "Australian",
               "labels": {"Australia", "General-Australian"}, "rhotic": False},
    "eng-NZ": {"name": "English (New Zealand)", "bcp47": "en-NZ", "variety": "New Zealand",
               "labels": {"New-Zealand"}, "rhotic": False},
    "eng-CA": {"name": "English (Canada)", "bcp47": "en-CA", "variety": "Canadian",
               "labels": {"Canada", "Canadian"}, "rhotic": True, "nurse": True},
    "eng-Scotland": {"name": "English (Scotland)", "bcp47": "en-Scotland", "variety": "Scottish",
                     "labels": {"Scotland"}, "rhotic": True},
    "eng-IN": {"name": "English (India)", "bcp47": "en-IN", "variety": "Indian",
               "labels": {"India"}, "rhotic": True},
    "eng-IE": {"name": "English (Ireland)", "bcp47": "en-IE", "variety": "Irish",
               "labels": {"Ireland"}, "rhotic": True},
    "eng-SG": {"name": "English (Singapore)", "bcp47": "en-SG", "variety": "Singaporean",
               "labels": {"Singapore", "Singapore-English"}, "rhotic": False},
    "eng-ZA": {"name": "English (South Africa)", "bcp47": "en-ZA", "variety": "South African",
               "labels": {"General-South-African", "South-Africa", "South-African"}, "rhotic": False},
}
LABELLED, UNLABELLED = "labelled", "unlabelled"
CARRIED, NO_MARK = "stress carried over", "no stress mark"
FROM_GRUUT, FROM_WIKIPRON = "gruut", "WikiPron"
OWN_SIDE = {"us": "American", "uk": "British"}


# ---------- reading one pronunciation ----------

def toks(ipa: str) -> list[str]:
    """Wiktionary IPA -> tokens in the corpus convention, brackets, syllable
    breaks and the non-syllabic mark out; an optional part stays marked by
    ( and ) tokens."""
    s = unicodedata.normalize("NFC", ipa.strip()).split(",")[0]
    s = s.replace("(", " ( ").replace(")", " ) ")
    out: list[str] = []
    for chunk in BREAKS.sub(" ", s).split():
        out.extend(u.replace(NONSYLLABIC, "") for u in hk.segment(chunk).split()
                   if u not in BREAK_CHARS and u.replace(NONSYLLABIC, ""))
    return out


def read_optional(tokens: list[str], rhotic: bool) -> list[str]:
    """an optional part is said, except that (ɹ) is read by the accent"""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if tokens[i] != "(":
            out.append(tokens[i])
            i += 1
            continue
        depth, content, j = 1, [], i + 1
        while j < len(tokens) and depth:
            if tokens[j] == "(":
                depth += 1
            elif tokens[j] == ")":
                depth -= 1
            if depth and tokens[j] not in "()":
                content.append(tokens[j])
            j += 1
        if content in (["ɹ"], ["r"]):
            if rhotic:
                out.append("ɹ")
        else:
            out.extend(content)
        i = j
    return out


def attach(tokens: list[str]) -> list[str]:
    """a length mark or diacritic left alone by the segmentation joins the token before it"""
    out: list[str] = []
    for t in tokens:
        if out and all(unicodedata.category(c) == "Mn" or c in "ːˑ" for c in t):
            out[-1] += t
        else:
            out.append(t)
    return out


def is_vowel(t: str) -> bool:
    return bool(t) and t[0] in VOWELS


def is_nucleus(t: str) -> bool:
    """a syllable's peak: a vowel, or a syllabic consonant"""
    return is_vowel(t) or SYLLABIC in t


def nuclei(tokens: list[str]) -> list[int]:
    """where the syllables start: the index of the first token of each run of
    vowels, and of each syllabic consonant (stress marks ignored)"""
    starts: list[int] = []
    prev_vowel = False
    for i, t in enumerate(tokens):
        if t in (PRIMARY, SECONDARY):
            continue
        v = is_vowel(t)
        if (v and not prev_vowel) or SYLLABIC in t:
            starts.append(i)
        prev_vowel = v
    return starts


def plain(tokens: list[str]) -> list[str]:
    """English phonemes only: no aspiration, no syllabic consonant, no length on
    a consonant, and the affricates whole (Wiktionary writes a quarter of them
    without the tie bar that the others have, and that gruut has)"""
    out: list[str] = []
    for t in tokens:
        t = t.replace(ASPIRATED, "")
        if not t:
            continue
        if SYLLABIC in t and t[0] not in VOWELS:
            out += ["ə", t.replace(SYLLABIC, "")]
        elif t[0] not in VOWELS:
            out.append(t.replace("ː", ""))
        else:
            out.append(t)
    joined: list[str] = []
    for t in out:
        if joined and (joined[-1], t) in (("d", "ʒ"), ("t", "ʃ")):
            joined[-1] += "͡" + t
        else:
            joined.append(t)
    return joined


def nurse(tokens: list[str]) -> list[str]:
    """the NURSE vowel is ɚ, stressed or not: ɜ and ɝ, with an ɹ after them,
    and ə ɹ become it. The stress mark before the vowel says which it is, as
    in gruut; Piper's lessac and ryan voices have no ɝ."""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        t, nxt = tokens[i], tokens[i + 1] if i + 1 < len(tokens) else ""
        if t in ("ɜ", "ɝ", "ɜː", "ɝː"):
            if nxt == "ɹ":
                i += 1
            t = "ɚ"
        elif t == "ə" and nxt == "ɹ" and not (i + 2 < len(tokens) and is_vowel(tokens[i + 2])):
            t, i = "ɚ", i + 1
        out.append(t)
        i += 1
    return out


def american(tokens: list[str]) -> list[str]:
    """General American as Wiktionary writes it: no length, a flap is t, the
    NURSE vowel of nurse()"""
    # iː, uː, ɑː and ɔː are the long vowels of another notation for the same
    # sounds; eː, æː and oː are not American phonemes (eː is how some write
    # the FACE vowel) and are left to be refused
    flat = {"iː": "i", "uː": "u", "ɑː": "ɑ", "ɔː": "ɔ", "ɝː": "ɝ", "ɾ": "t"}
    return nurse([flat.get(t, t) for t in plain(tokens)])


def british(tokens: list[str]) -> list[str]:
    """Received Pronunciation as Wiktionary writes it nine times in ten"""
    out: list[str] = []
    tokens = plain(tokens)
    for i, t in enumerate(tokens):
        if t in ("ɛː", "ɪː", "ʊː"):
            out += [t[0], "ə"]
        elif t == "əː":
            out.append("ɜː" if i and tokens[i - 1] == PRIMARY else "ə")
        else:
            out.append(t)
    return out


def mark_before_vowel(tokens: list[str]) -> list[str]:
    """Wiktionary places the mark before the syllable; it goes before the vowel.
    A mark with no vowel before the next mark stays where it is."""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if tokens[i] != PRIMARY:
            out.append(tokens[i])
            i += 1
            continue
        j = i + 1
        while j < len(tokens) and tokens[j] not in (PRIMARY, SECONDARY) and not is_nucleus(tokens[j]):
            j += 1
        if j < len(tokens) and is_nucleus(tokens[j]):
            out.extend(tokens[i + 1:j])      # the onset, then the mark, then (next round) the vowel
            out.append(PRIMARY)
            i = j
            continue
        out.append(PRIMARY)
        i += 1
    return out


def has_primary(tokens: list[str]) -> bool:
    return PRIMARY in tokens


def carry_stress(target: list[str], source: list[str]) -> list[str] | None:
    """the primary of `source` (the American row) put on the same syllable of
    `target` (a British row with no mark); None when the two differ in the
    number of syllables or the source has no mark"""
    if has_primary(target) or not has_primary(source):
        return None
    starts_t, starts_s = nuclei(target), nuclei(source)
    if not starts_s or len(starts_t) != len(starts_s):
        return None
    first = source.index(PRIMARY)           # the mark stands directly before its vowel
    k = next((n for n, s in enumerate(starts_s) if s >= first), None)
    if k is None or target[starts_t[k]:][0] == "ə":
        return None                         # never a stress mark on a bare schwa (a weak form)
    return target[:starts_t[k]] + [PRIMARY] + target[starts_t[k]:]


def signs(tokens: list[str]) -> tuple[list[str], list[str]]:
    """the British and the American signs in a token list. An optional part
    counts for what follows an r (bæɹ(ə)l has a vowel after it) but an
    optional r is itself no sign (kɑː(ɹ))."""
    marks: list[tuple[int, str]] = []           # (index, token) of what is said, brackets excluded
    depth = 0
    for t in tokens:
        if t == "(":
            depth += 1
        elif t == ")":
            depth -= 1
        elif t not in (PRIMARY, SECONDARY):
            marks.append((depth, "ɹ" if t == "r" else t))
    uk: list[str] = []
    us: list[str] = []
    for n, (depth, x) in enumerate(marks):
        vowel_before = n > 0 and is_vowel(marks[n - 1][1])
        vowel_after = n + 1 < len(marks) and is_vowel(marks[n + 1][1])
        if x == "ɒ" or x in ("ɑː", "ɔː", "ɜː"):
            uk.append(x)
        if x == "ə" and n + 1 < len(marks) and marks[n + 1][1] == "ʊ":
            uk.append("əʊ")
        if x in ("ɪ", "ɛ", "ʊ") and n + 1 < len(marks) and marks[n + 1][1] == "ə" and not vowel_before:
            uk.append(x + "ə")
        if x in ("ɝ", "ɚ") or (x == "o" and n + 1 < len(marks) and marks[n + 1][1] == "ʊ") or x == "ɑ":
            us.append(x)
        if x == "ɹ" and not depth and vowel_before and not vowel_after:
            us.append("r")
    return uk, us


def side(tokens: list[str], rhotic: bool = True) -> str:
    """which accent's notation a pronunciation shows: British, American,
    both or none. The r after a vowel is a sign only when `rhotic`: a form
    Wiktionary labels for an accent is not doubted for its r, since RP is
    written with a linking r and now and then a rhotic one (spɜːɹsən)."""
    uk, us = signs(tokens)
    if not rhotic:
        us = [x for x in us if x != "r"]
    if uk and not us:
        return "British"
    if us and not uk:
        return "American"
    return "both" if uk and us else "none"


def usable(entry: dict, accent: dict) -> tuple[list[str], list[str]]:
    """the entry's labelled forms and its unlabelled ones, each only when its
    notation is the accent's own or neutral (US and UK only), best first"""
    own = OWN_SIDE.get(accent.get("unlabelled"))
    lab, unl = labelled_forms(entry, accent["labels"]), unlabelled_forms(entry)
    if own:
        lab = [ipa for ipa in lab if side(toks(ipa), rhotic=False) in (own, "none")]
        unl = [ipa for ipa in unl if side(toks(ipa)) in (own, "none")]
    return lab, unl


def read(ipa: str, accent: dict) -> list[str]:
    """a Wiktionary pronunciation as the lexicon's tokens"""
    out = [t for t in toks(ipa) if t != SECONDARY and t not in TONES]
    out = attach(read_optional(out, accent["rhotic"]))
    out = [{"g": "ɡ", "r": "ɹ", "ɫ": "l"}.get(t, t) for t in out]
    # the mark first: a British əː is NURSE when it is stressed, and a
    # monosyllable only gets its mark here
    out = stress_monosyllable(mark_before_vowel(out))
    if accent.get("unlabelled") == "us":
        out = american(out)
    elif accent.get("unlabelled") == "uk":
        out = british(out)
    return nurse(out) if accent.get("nurse") else out


def split_vowels(tokens: list[str]) -> list[str]:
    """a token of two plain vowel letters is a diphthong the source wrote whole"""
    out: list[str] = []
    for t in tokens:
        if "͡" not in t and "͜" not in t and len(t) > 1 and all(c in VOWELS for c in t):
            out.extend(t)
        else:
            out.append(t)
    return out


def from_gruut(pron: str) -> list[str]:
    """gruut's row: the glued stress marks come off before their vowel, the
    diphthongs split, and the conventions of the American rows apply"""
    out: list[str] = []
    for t in pron.split():
        if t[:1] in (PRIMARY, SECONDARY):
            if t[0] == PRIMARY:
                out.append(PRIMARY)
            t = t[1:]
        out.extend(split_vowels([t]))
    return american(out)


def from_wikipron(pron: str) -> list[str]:
    """a row of the old British lexicon (WikiPron's scrape, no stress) in the same notation"""
    out = split_vowels([t.replace(NONSYLLABIC, "") for t in pron.split() if t not in (PRIMARY, SECONDARY)])
    return british([{"g": "ɡ", "r": "ɹ", "ɫ": "l"}.get(t, t) for t in out])


# ---------- reading the dump ----------

def key(word: str) -> str:
    """an English lexicon is lowercased throughout, Beyoncé as well as Poland"""
    return unicodedata.normalize("NFC", word).lower()


def latin_word(word: str) -> bool:
    return all(c in "-’'ʼ·" or unicodedata.name(c, "").startswith("LATIN") for c in word)


def phonemic(ipa: str) -> bool:
    return ipa.startswith("/") and ipa.rstrip().endswith("/")


def harvest(dump: Path) -> dict[str, list[dict]]:
    """every entry with a pronunciation, by word key"""
    entries: dict[str, list[dict]] = {}
    with dump.open(encoding="utf-8") as f:
        for n, line in enumerate(f):
            if '"ipa"' not in line:
                continue
            e = json.loads(line)
            word = unicodedata.normalize("NFC", str(e.get("word") or "").strip())
            pos = str(e.get("pos") or "")
            # a combining form is spelled with a hyphen at one end, whatever its part of speech
            if (not word_ok(word) or not latin_word(word) or len(word) > MAX_WORD_CHARS
                    or word[:1] == "-" or word[-1:] == "-" or not any(c.isalpha() for c in word)
                    or pos in AFFIX or set(e.get("tags") or []) & {"misspelling", "obsolete"}):
                continue
            sounds = [(s.get("tags") or [], s.get("ipa") or "", s.get("note") or "")
                      for s in (e.get("sounds") or []) if s.get("ipa")]
            if sounds:
                entries.setdefault(key(word), []).append(
                    {"pos": pos, "affix": False,
                     "sounds": sounds, "n": n})
    return entries


def note_rank(note: str, entry: dict) -> int:
    """the form of an isolated word: one noted strong or stressed first (a
    function word's citation form, as gruut and the voices have it), then one
    with no note, then the rest. An article is the exception: said alone it
    keeps its weak form."""
    if entry["pos"] == "article":
        return 1 if note else 0
    return 0 if STRONG.search(note) else 1 if not note else 2


def labelled_forms(entry: dict, labels: set[str]) -> list[str]:
    """the entry's forms labelled for the accent, the one to prefer first"""
    out = []
    for tags, ipa, note in entry["sounds"]:
        if set(tags) & labels and not set(tags) & (REJECTED | NOT_THE_WORD) and not AMBIGUOUS.search(ipa):
            out.append(((0 if phonemic(ipa) else 1, 0 if set(tags) - NEUTRAL <= labels | MAIN else 1, note_rank(note, entry)), ipa))
    return [ipa for _, ipa in sorted(out, key=lambda x: x[0])]


def unlabelled_forms(entry: dict) -> list[str]:
    """the entry's pronunciations with no label at all, or with only the label unstressed, the one to prefer first"""
    out = []
    for tags, ipa, note in entry["sounds"]:
        if set(tags) <= NEUTRAL and not AMBIGUOUS.search(ipa):
            out.append(((0 if phonemic(ipa) else 1, note_rank(note, entry)), ipa))
    return [ipa for _, ipa in sorted(out, key=lambda x: x[0])]


def labelled(entry: dict, labels: set[str]) -> str | None:
    """the form to prefer among an entry's forms for the accent"""
    forms = labelled_forms(entry, labels)
    return forms[0] if forms else None


def unlabelled(entry: dict) -> str | None:
    """the pronunciation to prefer among those with no label"""
    forms = unlabelled_forms(entry)
    return forms[0] if forms else None


def ordered(entries: dict[str, list[dict]], k: str) -> list[dict]:
    """a spelling's entries: words before names, letters and affixes, then file order"""
    return sorted(entries[k], key=lambda e: (e["pos"] in NOT_A_WORD or e["affix"], e["n"]))


# ---------- building the lexicons ----------

def clean(tokens: list[str], phonemes: set[str] | None = None) -> list[str] | None:
    """the row as it is written, or None: letters and marks, one kind of stress
    mark, each before a syllable's peak, and nothing outside the inventory"""
    out: list[str] = []
    for i, t in enumerate(tokens):
        if not t:
            continue
        if t == PRIMARY:
            if i + 1 < len(tokens) and is_nucleus(tokens[i + 1]):
                out.append(t)
            continue
        # a token is a letter with its marks: never a mark alone, never a symbol
        if not t or not unicodedata.category(t[0]).startswith("L") or any(unicodedata.category(c)[0] not in "LM" for c in t):
            return None
        out.append(t)
    if not out or out == [PRIMARY] or len(out) > MAX_PHONE_TOKENS:
        return None
    if phonemes and any(t not in phonemes for t in out):
        return None
    return out


Row = tuple[list[str], str]


def sole_run(tokens: list[str]) -> list[str] | None:
    """the vowels of a one-syllable row, or None"""
    starts = nuclei(tokens)
    if len(starts) != 1:
        return None
    run: list[str] = []
    for t in tokens[starts[0]:]:
        if not is_vowel(t):
            break
        run.append(t)
    return run


def stress_monosyllable(tokens: list[str]) -> list[str]:
    """one syllable and no mark: the mark goes in, unless the vowel is ə alone"""
    if PRIMARY in tokens or sole_run(tokens) in (None, ["ə"]):
        return tokens
    return tokens[:nuclei(tokens)[0]] + [PRIMARY] + tokens[nuclei(tokens)[0]:]


def gruut_row(pron: str | None) -> Row | None:
    g = from_gruut(pron) if pron else None
    return (g, FROM_GRUUT) if g is not None and clean(g, US_PHONEMES) else None


def accent_row(ipa: str, accent: dict) -> Row | None:
    """an accent's row from one of its labelled forms"""
    tokens = read(ipa, accent) if ipa else None
    return (tokens, LABELLED) if tokens is not None and clean(tokens) else None


def first(rows) -> Row | None:
    return next((r for r in rows if r), None)


def row_from(ipa: str, source: str, accent: dict, kind: str, american: list[str] | None) -> tuple[Row | None, Row | None]:
    """a Wiktionary pronunciation as (a complete row, the same without a stress
    mark as a last resort). Complete: a stress mark, or a weak form (one
    syllable whose vowel is ə). A British row with several syllables and no
    mark takes the American stress when the syllables correspond."""
    tokens = read(ipa, accent)
    phonemes = US_PHONEMES if kind == "us" else UK_PHONEMES
    if clean(tokens, phonemes) is None:
        return None, None
    if has_primary(tokens) or sole_run(tokens) == ["ə"]:
        return (tokens, source), None
    carried = carry_stress(tokens, american) if kind == "uk" and american else None
    if carried and clean(carried, phonemes):
        return (carried, f"{source}, {CARRIED}"), None
    return None, (tokens, f"{source}, {NO_MARK}")


def old_row(pron: str, american: list[str] | None) -> Row | None:
    """a row of the old British lexicon, in British or neutral notation only"""
    o = stress_monosyllable(from_wikipron(pron))
    if not clean(o, UK_PHONEMES) or side(o) not in ("British", "none"):
        return None
    if has_primary(o):
        return o, FROM_WIKIPRON
    carried = carry_stress(o, american) if american else None
    if carried and clean(carried, UK_PHONEMES):
        return carried, f"{FROM_WIKIPRON}, {CARRIED}"
    return o, f"{FROM_WIKIPRON}, {NO_MARK}"


def build(entries: dict[str, list[dict]], gruut: dict[str, str], old_uk: dict[str, str]) -> dict[str, dict[str, tuple[str, str]]]:
    """every accent's lexicon: word -> (pronunciation, source). A spelling's
    entries are taken in Wiktionary's order and the first that yields a row
    wins (a is the article, not the pronoun); within an entry, a labelled
    phonemic form, then for US gruut, then an unlabelled phonemic form, then
    a narrow one."""
    out: dict[str, dict[str, tuple[str, str]]] = {}
    for tag, accent in ACCENTS.items():
        lex: dict[str, tuple[str, str]] = {}
        kind = accent.get("unlabelled")                      # "us", "uk" or None
        inventory = {"us": US_PHONEMES, "uk": UK_PHONEMES}.get(kind)
        # every word any source holds: Wiktionary's, gruut's, the old British lexicon's
        for k in sorted(set(entries) | set(gruut) | set(old_uk)):
            american = out["eng-US"][k][0].split() if k in out.get("eng-US", {}) else None
            # (entry order, pronunciation, source) for every form the accent may take:
            # each entry's labelled forms, then its unlabelled ones, the best first
            forms = [(n, ipa, source) for n, e in enumerate(ordered(entries, k) if k in entries else ())
                     for ipas, source in zip(usable(e, accent), (LABELLED, UNLABELLED)) for ipa in ipas]
            if kind is None:
                row = first(accent_row(ipa, accent) for n, ipa, source in forms if source == LABELLED)
            else:
                # every form with the row it makes: (a complete row, the same without a stress mark as a last resort)
                rows = [(n, ipa, source, *row_from(ipa, source, accent, kind, american)) for n, ipa, source in forms]
                # one dictionary sets the American convention: gruut first, and
                # Wiktionary for the words it lacks
                row = gruut_row(gruut.get(k)) if kind == "us" else None
                # otherwise entry by entry, in Wiktionary's order: the first that yields a row wins
                for n in dict.fromkeys(n for n, *_ in rows) if row is None else ():
                    here = [r for r in rows if r[0] == n]
                    row = (first(r for _, ipa, source, r, spare in here if source == LABELLED and phonemic(ipa))
                           or first(r for _, ipa, source, r, spare in here if source == UNLABELLED and phonemic(ipa))
                           or first(r for _, ipa, source, r, spare in here if not phonemic(ipa)))
                    if row:
                        break
                # then the old British rows, then any row that has no stress mark
                row = row or (old_row(old_uk[k], american) if kind == "uk" and k in old_uk else None) or first(spare for *_, spare in rows)
            done = clean(row[0], inventory) if row else None
            if done:
                lex[k] = (" ".join(done), row[1])
        if kind is None:
            lex = common_symbols(lex)
        out[tag] = lex
    return out


def without_a_row(old_uk: dict[str, str], lex: dict[str, tuple[str, str]], entries: dict[str, list[dict]]) -> list[tuple[str, str]]:
    """the words of the old British lexicon that the rebuilt one has no row
    for, each with why: most have only an American pronunciation recorded"""
    out: list[tuple[str, str]] = []
    for k in sorted(set(old_uk) - set(lex)):
        es = entries.get(k, [])
        if not es:
            why = "no pronunciation in Wiktionary's dump"
        elif any(us[0] or us[1] for us in (usable(e, ACCENTS["eng-UK"]) for e in es)):
            why = "a British form is recorded but could not be used as it stands"
        else:
            why = "only an American pronunciation is recorded"
        out.append((k, why))
    return out


def common_symbols(lex: dict[str, tuple[str, str]]) -> dict[str, tuple[str, str]]:
    """an accent's rows without the ones using a symbol fewer than ACCENT_MIN_COUNT of its rows use"""
    counts = Counter(t for pron, _ in lex.values() for t in pron.split())
    return {w: row for w, row in lex.items() if all(counts[t] >= ACCENT_MIN_COUNT for t in row[0].split())}


def sign_check(entries: dict[str, list[dict]]) -> dict[str, int]:
    """the sign test on the labelled forms themselves: how many US-labelled entries
    show British signs, and UK-labelled entries American ones. These are
    editors' slips (a US form written with ɒ); their share of the labelled
    entries is the most the test can be wrong on an unlabelled one."""
    back = {"us": 0, "uk": 0, "us_labelled": 0, "uk_labelled": 0}
    for es in entries.values():
        for e in es:
            for which, accent in (("us", ACCENTS["eng-US"]), ("uk", ACCENTS["eng-UK"])):
                ipa = labelled(e, accent["labels"])
                if ipa:
                    back[f"{which}_labelled"] += 1
                    if side(toks(ipa), rhotic=False) == ("British" if which == "us" else "American"):
                        back[which] += 1
    return back


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def load_tsv(path: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            w, _, pron = line.partition("\t")
            if w.strip() and pron.strip():
                rows.setdefault(key(w.strip()), pron.strip())
    return rows


def report(tag: str, lex: dict[str, tuple[str, str]], digest: str, signs: dict[str, int]) -> dict[str, object]:
    symbols = Counter(t for pron, _ in lex.values() for t in pron.split())
    return {"accent": ACCENTS[tag]["name"], "bcp47": ACCENTS[tag]["bcp47"], "words": len(lex),
            "stress_marked": sum(1 for pron, _ in lex.values() if PRIMARY in pron),
            "sources": dict(sorted(Counter(source for _, source in lex.values()).items())),
            "symbols": len(symbols), "rare_symbols": sorted(t for t, n in symbols.items() if n < ACCENT_MIN_COUNT),
            "sign_test_on_labelled_entries": {k: signs[k] for k in ("us", "us_labelled", "uk", "uk_labelled")},
            "dump": DUMP_URL, "dump_sha256": digest}


def write(tag: str, lex: dict[str, tuple[str, str]], digest: str, signs: dict[str, int]) -> dict[str, object]:
    d = REPO / "staging" / tag
    d.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, str]] = {"kaikki": {}, "gruut.in-kaikki": {}, "wikipron.in-kaikki": {}}
    for w, (pron, source) in lex.items():
        files["kaikki" if source.startswith((LABELLED, UNLABELLED)) else f"{source.split(',')[0].lower()}.in-kaikki"][w] = pron
    for name, rows in files.items():
        if rows:
            (d / f"{name}.tsv").write_text("".join(f"{w}\t{rows[w]}\n" for w in sorted(rows)), encoding="utf-8")
        else:
            (d / f"{name}.tsv").unlink(missing_ok=True)
    (d / "LICENSE.kaikki").write_text(LICENSE, encoding="utf-8")
    subprocess.run([sys.executable, str(REPO / "scripts" / "merge_sources.py"), tag, "--staging", str(REPO / "staging")],
                   check=True, capture_output=True, text=True)
    made = report(tag, lex, digest, signs)
    (d / "english-accents.json").write_text(json.dumps(made, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return made


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--accents", nargs="*", default=list(ACCENTS), choices=list(ACCENTS))
    ap.add_argument("--report", action="store_true", help="print what would be written; write nothing")
    ap.add_argument("--dump", type=Path, default=REPO / "runs-onboard" / "dumps" / f"{DUMP_NAME}.jsonl")
    args = ap.parse_args()
    dump = args.dump
    if not (dump.exists() and dump.stat().st_size > 0):
        if args.report:
            raise SystemExit(f"no dump at {dump}")
        download(DUMP_NAME)
    digest = sha256(dump)
    if digest != DUMP_SHA256:
        print(f"note: this dump's sha256 is {digest[:12]}; the committed lexicons came from {DUMP_SHA256[:12]} ({DUMP_URL})")
    entries = harvest(dump)
    signs = sign_check(entries)
    print(f"sign test on the labelled entries: {signs['us']} of {signs['us_labelled']:,} US-labelled show British signs, "
          f"{signs['uk']} of {signs['uk_labelled']:,} UK-labelled American ones")
    gruut, old_uk = load_tsv(REPO / GRUUT), load_tsv(REPO / OLD_UK)
    lexicons = build(entries, gruut, old_uk)
    if "eng-UK" in args.accents and not args.report:
        missing = without_a_row(old_uk, lexicons["eng-UK"], entries)
        (REPO / "staging/eng-UK/without-a-row.txt").write_text(
            "# words of the British lexicon until 2026-11-30 (wikipron.tsv) that the rebuilt lexicon has no row for,\n"
            "# and why (scripts/build_english_accents.py; docs/english-accents.md)\n"
            + "".join(f"{w}\t{why}\n" for w, why in missing), encoding="utf-8")
    for tag in args.accents:
        made = report(tag, lexicons[tag], digest, signs) if args.report else write(tag, lexicons[tag], digest, signs)
        tiers = ", ".join(f"{v:,} {k}" for k, v in made["sources"].items())
        print(f"{tag:13} {made['words']:>7,} words, {made['stress_marked'] / made['words']:6.1%} with a stress mark, "
              f"{made['symbols']} symbols | {tiers}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
