#!/usr/bin/env python3
"""Backfill Gujarati's lookup tier where two independent readers agree.

  python3 scripts/backfill_gujarati.py             # write the files
  python3 scripts/backfill_gujarati.py --check     # do the committed files still come out the same?
  python3 scripts/backfill_gujarati.py --report    # measure, write nothing
  python3 scripts/backfill_gujarati.py --scope     # rank the lexicon's misses in running text again

Why
  The Gujarati lexicon is Wiktionary's 4,086 rows. In running text they
  cover a quarter of the tokens. What they lack is inflected forms, case
  endings and the numbers, and Wiktionary has no entry for most of them,
  so no scrape can fetch them (issue #18). A number is the commonest word
  a lexicon lacks: rust-tts-wrapper spells 0-99 in the 100 words of
  CLDR's Gujarati spellout-cardinal, then સો, હજાર, લાખ and કરોડ, and
  Wiktionary gives IPA for 62 of the 100 and for the four scale words.

How
  Two readers that work from the spelling alone read each word: espeak-ng's
  Gujarati voice and the phonemizer of YashDayani/gujarati-tts (Apache-2.0).
  Each is written into the lexicon's notation by a fixed table (ESPEAK and
  VOCA below). A row is kept where the two agree exactly.

  The numbers come first. Where the two read a number differently it is
  settled by hand (SETTLED), each on number words Wiktionary does attest;
  where they agree on such a word, their reading has to equal the settled
  row. Two conventions of the attested number words are applied to them
  last, since neither reader makes them, and the script checks that the
  attested rows still bear them out before it uses them: ડ is written ɽ
  (અડસઠ, સડસઠ, સાડત્રીસ, આડત્રીસ) and ચો- is ɔ (ચોવીસ, ચોત્રીસ,
  ચોપન, ચોસઠ). બોતેર is ɔ where the three other -ોતેર words are o; the
  new rows follow the three.

  Then come the words of running text. --scope reads the whole Gujarati
  Wikipedia from its public dump, keeps the prose of its articles and ranks
  the lexicon's misses by how often they came in it; the ranking is kept in
  staging/guj/lookup-candidates.json. The dump changes, so it is read once
  and every later run reads the list. A candidate is kept only if it came
  at least MIN_COUNT times, and no more than MAX_CANDIDATES are, the most
  frequent first.

  Each run measures the readers again, on the attested rows: of the words
  on which they agree, how many equal Wiktionary's row. It refuses to write
  unless that precision stands MIN_MARGIN above the guesser's holdout rate
  on at least MIN_AGREED agreed rows, the gate set for generated rows in
  issue #13. The rows of running text are mostly inflected forms, so the
  same measurement is made separately on the attested words that carry a
  case or participle ending, and on the attested number words.

Licence
  espeak-ng is GPLv3. Here it is a checker: a kept row is the Apache-2.0
  reader's, and espeak's own string is compared with it and discarded.
  Nothing of espeak's data is copied out. The settled rows and the two
  conventions are Wiktionary's readings, composed: CC BY-SA 4.0, as the
  lexicon they stand beside.

Where they go
  staging/guj/backfill.tsv, behind the lexicon in the `gu` bundle
  (build.py: extra_paths): the numbers, then the words of running text in
  the order of their ranking. It is never merged into merged.tsv, which the
  training corpus is built from: generated rows do not train the models.
"""
from __future__ import annotations

import argparse
import bz2
import hashlib
import importlib
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STAGING = REPO / "staging" / "guj"
WORK = REPO / "runs-gujarati"                    # gitignored (runs*/)
CANDIDATES = STAGING / "lookup-candidates.json"
DUMP = "https://dumps.wikimedia.org/guwiki/latest/guwiki-latest-pages-articles.xml.bz2"
MIN_MARGIN = 0.10                                 # the agreed rows' precision over the guesser's holdout rate
MIN_AGREED = 100                                  # and on at least this many agreed rows
MIN_COUNT = 30                                    # a candidate came at least this many times in the whole Wikipedia
MAX_CANDIDATES = 5_000                            # and no more than this many are read, the most frequent first
sys.path.insert(0, str(REPO / "scripts"))
import scope_vocabulary as sv  # noqa: E402  (its tokenizer: NFC, casefolded, no digits)

# 0-99 as CLDR's spellout-cardinal spells them (common/rbnf/gu.xml), which is
# what rust-tts-wrapper's GujaratiNormalizer emits.
NUMBERS = (
    "શૂન્ય એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ "
    "દસ અગિયાર બાર તેર ચૌદ પંદર સોળ સત્તર અઢાર ઓગણીસ "
    "વીસ એકવીસ બાવીસ તેવીસ ચોવીસ પચ્ચીસ છવીસ સત્તાવીસ અઠ્ઠાવીસ ઓગણત્રીસ "
    "ત્રીસ એકત્રીસ બત્રીસ તેત્રીસ ચોત્રીસ પાંત્રીસ છત્રીસ સાડત્રીસ આડત્રીસ ઓગણચાલીસ "
    "ચાલીસ એકતાલીસ બેતાલીસ તેતાલીસ ચુંમાલીસ પિસ્તાલીસ છેતાલીસ સુડતાલીસ અડતાલીસ ઓગણપચાસ "
    "પચાસ એકાવન બાવન ત્રેપન ચોપન પંચાવન છપ્પન સત્તાવન અઠ્ઠાવન ઓગણસાઠ "
    "સાઠ એકસઠ બાસઠ ત્રેસઠ ચોસઠ પાંસઠ છાસઠ સડસઠ અડસઠ ઓગણસિત્તેર "
    "સિત્તેર એકોતેર બોતેર તોતેર ચુમોતેર પંચોતેર છોતેર સિત્યોતેર અઠ્યોતેર ઓગણએંસી "
    "એંસી એક્યાસી બ્યાસી ત્યાસી ચોર્યાસી પંચાસી છ્યાસી સિત્યાસી અઠ્યાસી નેવ્યાસી "
    "નેવું એકાણું બાણું ત્રાણું ચોરાણું પંચાણું છન્નું સત્તાણું અઠ્ઠાણું નવાણું"
).split()
SCALE = "સો હજાર લાખ કરોડ".split()        # 100, 1,000, 100,000, 10,000,000

# espeak-ng's phoneme mnemonics for Gujarati (-x), each as the symbol the
# attested rows use for that sound. The rows do not mark the length of i and
# u, nor the murmured ə (espeak's @3). A mnemonic not listed here fails the
# word: it is not kept. N (anusvara) is dealt with in espeak_row().
ESPEAK = {
    "a:": "ɑ", "V": "ə", "@": "ə", "@-": "ə", "@2": "ə", "@3": "ə",
    "I": "i", "i": "i", "i:": "i", "U": "u", "u": "u", "u:": "u",
    "e:": "eː", "o:": "o", "E": "ɛ", "O": "ɔ",
    "aI": ("ə", "i"), "aU": ("ə", "u"),                         # ઐ, ઔ as the rows write them
    "V~": "ɑ̃", "u~": "ũ", "i~": "ĩ", "e~:": "ɛ̃",
    "k": "k", "k#": "kʰ", "g": "ɡ", "g#": "ɡʱ",
    "c": "t͡ʃ", "c#": "t͡ʃʰ", "J": "d͡ʒ", "z": "d͡ʒʱ",
    "t.": "ʈ", "t.#": "ʈʰ", "d.": "ɖ", "d.#": "ɖʱ", "n.": "ɳ", "n^": "ɲ", "r.": "ɭ", "s.": "ʂ",
    "t": "t̪", "t#": "t̪ʰ", "d": "d̪", "d#": "d̪ʱ", "n": "n",
    "p": "p", "p#": "pʰ", "b": "b", "b#": "bʱ", "m": "m",
    "r": "ɾ", "*": "ɾ", "l": "l", "v": "ʋ", "w": "ʋ", "j": "j",    # *: a ર between vowels
    "s": "s", "S": "ʃ", "H": "ɦ", "f": "f",
}
# espeak's N before a consonant is that consonant's nasal
PLACE = {"k": "ŋ", "k#": "ŋ", "g": "ŋ", "g#": "ŋ", "c": "ɲ", "c#": "ɲ", "J": "ɲ", "z": "ɲ",
         "t.": "ɳ", "t.#": "ɳ", "d.": "ɳ", "d.#": "ɳ", "t": "n", "t#": "n", "d": "n", "d#": "n",
         "p": "m", "p#": "m", "b": "m", "b#": "m"}
VOWELS = {"ə", "ɑ", "i", "u", "eː", "o", "ɛ", "ɔ"}
TILDE = "\u0303"

# The phonemizer of YashDayani/gujarati-tts: five files at this commit, unmodified,
# Apache-2.0 (https://github.com/YashDayani/gujarati-tts). Downloaded once into
# WORK, each file checked against its sha256.
VOCA_COMMIT = "9d191b27f5eaf5725567ababcee67a32e55ed882"
VOCA_FILES = {
    "__init__.py": "d892d1bd27acfab814ddd39faf9fda7c4fc130862053ba9c45dce028c6993739",
    "phonemizer.py": "81e2e9f5f2d53b42ffd6b7704463941d17fae64af1bb9d42a8c76bfef9811cd3",
    "symbols.py": "dddcf36e09d3cf46d859dc002e6e67d1dfc634970b624637eb7ac4ffc0e7e008",
    "lexicon.py": "677c952ab30d7aeeba80f51cb9d65f67195ea577fbaf856a835b46321d9674e1",
    "numbers.py": "e96db6f64977e4a9dfb4e150b2d7d499ac0c38e709ab1a2254cf24ec70beaed8",
    "data/pronunciations.tsv": "45659543ebd2a95103c2dcadd8b426d75d7e48bd7394a426a6554b240f17ea30",
}
# Its phones as the symbols the attested rows use: affricates with a tie bar,
# a for ɑ, r for ɾ, and ફ as pʰ, the way most attested rows write it
VOCA = {
    "ə": "ə", "a": "ɑ", "i": "i", "u": "u", "e": "eː", "o": "o", "ɛ": "ɛ", "ɔ": "ɔ",
    "ũ": "ũ", "ã": "ɑ̃", "ĩ": "ĩ", "ẽ": "ɛ̃", "õ": "ɔ̃", "ə̃": "ə̃",
    "k": "k", "kʰ": "kʰ", "ɡ": "ɡ", "ɡʱ": "ɡʱ", "ŋ": "ŋ",
    "tʃ": "t͡ʃ", "tʃʰ": "t͡ʃʰ", "dʒ": "d͡ʒ", "dʒʱ": "d͡ʒʱ", "ɲ": "ɲ",
    "ʈ": "ʈ", "ʈʰ": "ʈʰ", "ɖ": "ɖ", "ɖʱ": "ɖʱ", "ɳ": "ɳ", "ɽ": "ɽ",
    "t̪": "t̪", "t̪ʰ": "t̪ʰ", "d̪": "d̪", "d̪ʱ": "d̪ʱ", "n": "n",
    "p": "p", "f": "pʰ", "b": "b", "bʱ": "bʱ", "m": "m",
    "j": "j", "r": "ɾ", "l": "l", "ɭ": "ɭ", "ʋ": "ʋ", "ʃ": "ʃ", "s": "s", "ɦ": "ɦ", "z": "z",
}

# Words the two readers read differently: the row, and the pieces of attested
# number words it rests on. Before a vowel, ઓગણ- keeps the ə it has before a
# consonant (ઓગણત્રીસ); a doubled letter is written doubled; anusvara before a
# stop is that stop's nasal.
SETTLED = {
    "પચ્ચીસ": ("p ə t͡ʃ t͡ʃ i s", (("સિત્તેર", "t̪ t̪"), ("છપ્પન", "p p"))),
    "ચુંમાલીસ": ("t͡ʃ u m m ɑ l i s", (("પંચાવન", "ə ɲ t͡ʃ"),)),
    "ઓગણસિત્તેર": ("o ɡ ə ɳ s i t̪ t̪ eː ɾ", (("ઓગણત્રીસ", "o ɡ ə ɳ"), ("સિત્તેર", "s i t̪ t̪ eː ɾ"))),
    "ઓગણએંસી": ("o ɡ ə ɳ ɛ̃ s i", (("ઓગણત્રીસ", "o ɡ ə ɳ"), ("એંસી", "ɛ̃ s i"))),
    "સત્તાણું": ("s ə t̪ t̪ ɑ ɳ ũ", (("સત્તાવીસ", "s ə t̪ t̪ ɑ"), ("અથાણું", "ɑ ɳ ũ"))),
    "અઠ્ઠાણું": ("ə ʈʰ ʈʰ ɑ ɳ ũ", (("અઠ્ઠાવીસ", "ə ʈʰ ʈʰ ɑ"), ("અથાણું", "ɑ ɳ ũ"))),
}


# ---------- the readers ----------

def parse_espeak_line(text: str) -> list[str]:
    """one word as espeak-ng -x --sep=| prints it: "p|'a:|s|e:". Phonemes come
    separated by '|' and, at times, by a space. The stress marks go, and so
    does the marker (#X1, #X2) of a vowel sign standing alone. A consonant that
    carries a virama ends in ':' and is sometimes glued to the consonant
    after it (t:j): the two are parted."""
    out: list[str] = []
    for chunk in text.replace("|", " ").split():
        if chunk.startswith("#X"):                  # a vowel sign standing alone
            chunk = chunk[3:]
        chunk = chunk.strip("',")
        if not chunk or chunk.startswith("_"):
            continue
        if chunk.endswith(":") and chunk not in ESPEAK and ":" in chunk[:-1]:
            left, _, glued = chunk.rpartition(":")
            out.append(left + ":")
            if glued:
                out.append(glued)
        else:
            out.append(chunk)
    return out


def _is_vowel(token: str) -> bool:
    v = ESPEAK.get(token)
    if isinstance(v, tuple):                                    # ઐ, ઔ
        return True
    if not isinstance(v, str):
        return False
    plain = "".join(c for c in unicodedata.normalize("NFD", v) if unicodedata.category(c) != "Mn")
    return plain in VOWELS


def espeak_row(tokens: list[str]) -> list[str] | None:
    """espeak's mnemonics as a row of the lexicon, or None if one is unknown.
    A consonant with a virama (t:) is a doubled consonant before a vowel
    (સિત્તેર, અક્કલ) and a single one before another consonant (ત્ય); c#:
    and d#: are ચ્છ and દ્ધ, the second member aspirated."""
    out: list[str] = []
    for i, t in enumerate(tokens):
        if t in ESPEAK:
            v = ESPEAK[t]
            out.extend([v] if isinstance(v, str) else v)
        elif t == "N":
            nxt = next((x for x in tokens[i + 1:] if x != "N"), None)
            if nxt in PLACE:
                out.append(PLACE[nxt])
            elif out and out[-1] in VOWELS:
                out[-1] += TILDE
            else:
                return None
        elif t.endswith(":") and t[:-1] in ESPEAK and isinstance(ESPEAK[t[:-1]], str) and ESPEAK[t[:-1]] not in VOWELS:
            base = t[:-1]
            first, second = ESPEAK[base], ESPEAK[base]
            if base.endswith("#") and base[:-1] in ESPEAK:
                first, second = ESPEAK[base[:-1]], ESPEAK[base]
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            out.extend([first, second] if nxt is not None and _is_vowel(nxt) else [first])
        else:
            return None
    return out or None


def espeak(words: list[str]) -> dict[str, list[str] | None]:
    """espeak-ng's reading of each word, in the lexicon's notation"""
    if not shutil.which("espeak-ng"):
        raise SystemExit("espeak-ng is not installed: apt install espeak-ng")
    cmd = ["espeak-ng", "-q", "-v", "gu", "-x", "--sep=|"]

    def one(w: str) -> list[str] | None:
        try:
            return espeak_row(parse_espeak_line(subprocess.run([*cmd, w], capture_output=True, text=True).stdout))
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(words, pool.map(one, words)))


_voca = None


def load_voca():
    """the phonemizer of YashDayani/gujarati-tts at VOCA_COMMIT, unmodified"""
    global _voca
    if _voca is not None:
        return _voca
    pkg = WORK / "gujarati_voca"
    for rel, digest in VOCA_FILES.items():
        f = pkg / rel
        if f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == digest:
            continue
        url = f"https://raw.githubusercontent.com/YashDayani/gujarati-tts/{VOCA_COMMIT}/src/gujarati_voca/{rel}"
        req = urllib.request.Request(url, headers={"User-Agent": "voicegarden-lexicons"})
        data = urllib.request.urlopen(req, timeout=60).read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"{url}: its sha256 is not the one pinned in this script")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    if str(WORK) not in sys.path:
        sys.path.insert(0, str(WORK))
    phon = importlib.import_module("gujarati_voca.phonemizer")
    _voca = (phon, sorted(importlib.import_module("gujarati_voca.symbols").PHONES, key=len, reverse=True))
    return _voca


def segment(text: str, phones: list[str]) -> list[str]:
    """a string of phones cut into its symbols, the longest first"""
    out: list[str] = []
    i = 0
    while i < len(text):
        for p in phones:
            if text.startswith(p, i):
                out.append(p)
                i += len(p)
                break
        else:
            out.append(text[i])
            i += 1
    return out


def voca_row(phones: list[str]) -> list[str] | None:
    out = []
    for p in phones:
        if p not in VOCA:
            return None
        out.append(VOCA[p])
    return out or None


def voca(words: list[str]) -> dict[str, list[str] | None]:
    """the phonemizer's reading of each word, in the lexicon's notation"""
    phon, inventory = load_voca()
    out: dict[str, list[str] | None] = {}
    for w in words:
        try:
            out[w] = voca_row(segment(phon.ipa(w), inventory))
        except phon.NothingToPronounce:
            out[w] = None
    return out


# ---------- the row ----------

def fold(phones: list[str], word: str) -> list[str]:
    """two conventions of the attested number words, which neither reader
    makes: ડ is ɽ, and ચો- is ɔ"""
    out = ["ɽ" if p == "ɖ" else p for p in phones]
    if word.startswith("ચો") and "o" in out:
        out[out.index("o")] = "ɔ"
    return out


def check_conventions(lexicon: dict[str, str]) -> list[str]:
    """do the attested rows still bear out the two conventions and the
    settled rows? A message for each that does not."""
    bad = []
    for w in NUMBERS:
        if w not in lexicon:
            continue
        row = lexicon[w].split()
        if "ડ" in w and "ɖ" in row:
            bad.append(f"{w}: ડ is written ɖ, not ɽ")
        if w.startswith("ચો") and "o" in row:
            bad.append(f"{w}: ચો- is written o, not ɔ")
    for w, (row, anchors) in SETTLED.items():
        for anchor, piece in anchors:
            if anchor not in lexicon or f" {piece} " not in f" {lexicon[anchor]} ":
                bad.append(f"{w} rests on {anchor} being read with '{piece}', which the lexicon does not have")
        if w in lexicon:
            bad.append(f"{w} is attested now: drop it from SETTLED")
    return bad


# ---------- running text ----------

def gujarati(token: str) -> bool:
    """a token wholly in the Gujarati block"""
    return all("\u0A80" <= c <= "\u0AFF" for c in token)


def strip_wikitext(text: str) -> str:
    """the prose of a page, roughly what a reader sees: no markup, no
    template names and no parameter names; the values a template is given
    stay, since names are given to them"""
    gone = r"<(ref|gallery|math|source|syntaxhighlight|pre|timeline|score|imagemap|mapframe)\b[^>]*>.*?</\1\s*>"
    text = re.sub(gone, " ", text, flags=re.S | re.I)
    text = re.sub(r"<ref\b[^>]*>", " ", text)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"\[\[[^\[\]|:]*:[^\[\]|]*(?:\|[^\[\]]*)?\]\]", " ", text)     # a category, a file, another wiki's page
    text = re.sub(r"\[\[[^\[\]|]*\|([^\[\]]*)\]\]", r"\1", text)                   # [[target|label]]: the label
    text = re.sub(r"\[\[([^\[\]|]*)\]\]", r"\1", text)                             # [[target]]
    text = re.sub(r"\[https?://\S+\s+([^\]]*)\]", r"\1", text)                      # [url label]
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\{\{\s*[^{}|=]*", " ", text)                                    # a template's name
    text = re.sub(r"\|\s*[^{}|=]*=", " ", text)                                     # a parameter's name
    text = re.sub(r"[{}|]|<[^>]*>", " ", text)
    text = re.sub(r"'{2,}|~{3,}|={2,}", " ", text)
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\r\u00a0]+", " ", text)).strip()


def wikipedia(refresh: bool) -> str:
    """the prose of every article of the Gujarati Wikipedia, from its public
    dump. About 36 MB compressed: downloaded once and kept as text, one
    paragraph of newlines between two articles."""
    dump, text = WORK / "guwiki.xml.bz2", WORK / "guwiki.txt"
    if not text.exists() or refresh:
        if not dump.exists() or refresh:
            WORK.mkdir(parents=True, exist_ok=True)
            agent = "voicegarden-lexicons/1.0 (https://github.com/AACTools/voicegarden-lexicons; scripts/backfill_gujarati.py --scope)"
            with urllib.request.urlopen(urllib.request.Request(DUMP, headers={"User-Agent": agent}), timeout=120) as r, dump.open("wb") as out:
                shutil.copyfileobj(r, out, 1 << 20)
        n = 0
        with bz2.open(dump, "rb") as f, text.open("w", encoding="utf-8") as out:
            for _, elem in ET.iterparse(f, events=("end",)):
                if elem.tag.endswith("}page"):
                    body = elem.findtext("./{*}revision/{*}text") or ""
                    if (elem.findtext("{*}ns") or "") == "0" and not body.lstrip().startswith("#"):
                        out.write(strip_wikitext(body) + "\n\n")
                        n += 1
                    elem.clear()
        print(f"   {dump.name}: {n:,} articles, {text.stat().st_size / 1e6:.0f} MB of prose", flush=True)
    return text.read_text(encoding="utf-8")


def scope(refresh: bool) -> dict[str, object]:
    """the lexicon's misses in the running text of the Wikipedia, most
    frequent first"""
    lexicon = load_tsv(STAGING / "merged.tsv")
    prose = wikipedia(refresh)
    counts: Counter[str] = Counter()
    for line in prose.split("\n"):
        counts.update(sv.tokenize(line))
    native = {t: n for t, n in counts.items() if gujarati(t)}
    missed = sorted(((t, n) for t, n in native.items() if t not in lexicon), key=lambda x: (-x[1], x[0]))
    kept = [(t, n) for t, n in missed if n >= MIN_COUNT][:MAX_CANDIDATES]
    return {"date": time.strftime("%Y-%m-%d"),
            "source": "the prose of every article of the Gujarati Wikipedia (dumps.wikimedia.org, guwiki-latest-pages-articles)",
            "articles": prose.count("\n\n"), "tokens": sum(native.values()), "types": len(native),
            "missed_tokens": sum(n for _, n in missed), "min_count": MIN_COUNT, "max_candidates": MAX_CANDIDATES,
            "candidates": kept}


def print_scope(info: dict[str, object]) -> None:
    tot, missed = info["tokens"], info["missed_tokens"]
    cand = info["candidates"]                                              # type: ignore[index]
    run, marks = 0, (100, 500, 1000, 2000, len(cand))
    print(f"scope: {info['articles']:,} articles, {tot:,} Gujarati tokens, {info['types']:,} types; the lexicon covers "
          f"{1 - missed / tot:.1%} of the tokens | {len(cand):,} candidates (seen at least {info['min_count']} times), "
          f"{sum(n for _, n in cand):,} tokens = {sum(n for _, n in cand) / tot:.1%} of all")
    for i, (t, n) in enumerate(cand, 1):
        run += n
        if i in marks:
            print(f"   the first {i:,} candidates: {run:,} tokens = {run / tot:.1%} of all")


# ---------- the whole file ----------

def number_rows(lexicon: dict[str, str]) -> dict[str, tuple[str, str]]:
    """word -> (row, how it was come by) for the numbers the lexicon lacks"""
    problems = check_conventions(lexicon)
    if problems:
        raise SystemExit("the lexicon no longer bears out the backfill:\n  " + "\n  ".join(problems))
    missing = [w for w in NUMBERS + SCALE if w not in lexicon]
    e, v = espeak(missing), voca(missing)
    rows: dict[str, tuple[str, str]] = {}
    for w in missing:
        if e[w] is not None and e[w] == v[w]:
            if w in SETTLED and " ".join(e[w]) != SETTLED[w][0]:
                raise SystemExit(f"the two readers now agree on {w}, and not on the settled row: {e[w]} against {SETTLED[w][0]}")
            rows[w] = (" ".join(fold(e[w], w)), "agreed")
        elif w in SETTLED:
            rows[w] = (SETTLED[w][0], "settled")
        else:
            raise SystemExit(f"no reading for {w}: espeak {e[w]}, phonemizer {v[w]}")
    return rows


def build(lexicon: dict[str, str], candidates: list[list]) -> dict[str, object]:
    rows = number_rows(lexicon)
    todo = [w for w, _ in candidates if w not in lexicon and w not in rows]
    e, v = espeak(todo), voca(todo)
    lookup = {w: " ".join(e[w]) for w in todo if e[w] is not None and e[w] == v[w]}
    # measure: on every attested row, on the attested words that carry a case
    # or participle ending (what most of the running-text rows are), and on
    # the attested number words
    attested = sorted(lexicon)
    e, v = espeak(attested), voca(attested)
    m: dict[str, object] = {"tried": 0, "agreed": 0, "right": 0, "ended": 0}
    for w in attested:
        if e[w] is None or v[w] is None:
            continue
        m["tried"] += 1
        if inflected(w):
            m["ended"] += 1
        if e[w] == v[w]:
            m["agreed"] += 1
            m["right"] += e[w] == lexicon[w].split()
    na = [w for w in NUMBERS + SCALE if w in lexicon]
    m["numbers_attested"] = len(na)
    m["numbers_agreed"] = sum(1 for w in na if e[w] is not None and e[w] == v[w])
    m["numbers_right"] = sum(1 for w in na if e[w] is not None and e[w] == v[w] == lexicon[w].split())
    ended = [w for w in attested if inflected(w) and e[w] is not None and e[w] == v[w]]
    m["inflected_agreed"] = len(ended)
    m["inflected_right"] = sum(e[w] == lexicon[w].split() for w in ended)
    m["precision"] = (m["right"] / m["agreed"]) if m["agreed"] else 0.0
    m["precision_numbers"] = (m["numbers_right"] / m["numbers_agreed"]) if m["numbers_agreed"] else 0.0
    m["precision_inflected"] = (m["inflected_right"] / m["inflected_agreed"]) if m["inflected_agreed"] else 0.0
    m["guesser"] = guesser_rate()
    m["missing"] = len(rows)
    m["settled"] = sum(1 for r in rows.values() if r[1] == "settled")
    m["candidates"] = len(candidates)
    m["lookup"] = lookup
    m["rows"] = rows
    return m


def guesser_rate() -> float:
    """the guesser's holdout exact rate, from the log of its last training"""
    return json.loads((STAGING / "g2p.train.log.json").read_text())["exact"] / 100


# the case and participle endings of the words of running text that the
# lexicon lacks: -માં, -ના, -વાળા, -એલો and the like
CASE_ENDINGS = sorted([
    "માંથી", "વાળા", "વાળી", "વાળું", "વાળો", "એલા", "એલી", "એલું", "એલો", "વામાં", "માં", "થી",
    "ના", "ની", "નો", "નું", "ને", "એ", "તા", "તી", "તો", "તું", "લા", "લી", "લો", "લું",
    "વા", "વી", "વું", "વો", "આવન", "આવી", "ઓ", "ઇ", "ે", "ો", "ઈ",
], key=len, reverse=True)


def inflected(word: str) -> bool:
    """the word ends in one of the case or participle endings, with a stem
    before it"""
    return any(word.endswith(e) and len(word) > len(e) + 1 for e in CASE_ENDINGS)


def load_tsv(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "\t" in line:
            w, _, p = line.partition("\t")
            out.setdefault(w, p.strip())
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare with the committed files; exit 1 if they differ")
    ap.add_argument("--report", action="store_true", help="measure, write nothing")
    ap.add_argument("--scope", action="store_true", help="rank the lexicon's misses in the prose of the whole Gujarati Wikipedia and write lookup-candidates.json")
    ap.add_argument("--refresh", action="store_true", help="with --scope: download the Wikipedia dump again")
    args = ap.parse_args()
    lexicon = load_tsv(STAGING / "merged.tsv")
    if args.scope:
        info = scope(args.refresh)
        print_scope(info)
        if not args.report:
            CANDIDATES.write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"   wrote {CANDIDATES.relative_to(REPO)}")
    if not CANDIDATES.exists():
        raise SystemExit(f"no {CANDIDATES.relative_to(REPO)}: run with --scope first")
    candidates = json.loads(CANDIDATES.read_text(encoding="utf-8"))["candidates"]
    version = subprocess.run(["espeak-ng", "--version"], capture_output=True, text=True).stdout.strip().split("\n")[0].split("Data at")[0].strip()
    m = build(lexicon, candidates)
    print(f"gu: {m['missing']} number words the lexicon lacks | on every attested row: the two readers agree on "
          f"{m['agreed']:,} of {m['tried']:,} words and are right on {m['right']:,} of them ({m['precision']:.1%}; "
          f"the guesser's holdout rate is {m['guesser']:.1%}) | on the {m['numbers_attested']} attested number words: "
          f"agree on {m['numbers_agreed']}, right on {m['numbers_right']} ({m['precision_numbers']:.1%}) | "
          f"on the attested words with a case or participle ending: agree on {m['inflected_agreed']}, "
          f"right on {m['inflected_right']} ({m['precision_inflected']:.1%}) | "
          f"kept {m['missing']} ({m['settled']} settled by hand) and {len(m['lookup']):,} of {m['candidates']:,} running-text candidates")
    if m["agreed"] < MIN_AGREED or m["precision"] - m["guesser"] < MIN_MARGIN:
        print(f"   !! not {MIN_MARGIN:.0%} above the guesser on {MIN_AGREED} agreed rows: not writing")
        return 1
    order = {w: n for n, w in enumerate(NUMBERS + SCALE)}
    text = "".join(f"{w}\t{m['rows'][w][0]}\n" for w in sorted(m["rows"], key=order.get))
    text += "".join(f"{w}\t{row}\n" for w, row in m["lookup"].items())
    tsv = STAGING / "backfill.tsv"
    if args.check:
        if not tsv.exists() or tsv.read_text(encoding="utf-8") != text:
            print(f"   !! {tsv.relative_to(REPO)} differs from what the script makes now")
            return 1
        print(f"   {tsv.relative_to(REPO)} reproduces byte for byte")
    elif not args.report:
        tsv.write_text(text, encoding="utf-8")
        (STAGING / "backfill-provenance.txt").write_text(
            PROVENANCE.format(version=version, commit=VOCA_COMMIT[:10], lookup=len(m["lookup"]),
                              **{k: v for k, v in m.items() if k not in ("lookup", "rows")}), encoding="utf-8")
        print(f"   wrote {tsv.relative_to(REPO)} and backfill-provenance.txt")
    return 0


PROVENANCE = """backfill.tsv: {missing} number words and {lookup:,} words of running text, for
lookup, not for training.
The numbers are Gujarati's 0-99 that Wiktionary lacks, spelled as CLDR's
spellout-cardinal spells them (the words rust-tts-wrapper's number normalizer
emits). Then come the words of running text that the lexicon lacks, the most
frequent in the prose of the whole Gujarati Wikipedia, in the order of how
often they came in it (staging/guj/lookup-candidates.json).
Each row is the reading of the phonemizer of YashDayani/gujarati-tts (Apache-2.0,
github.com/YashDayani/gujarati-tts at {commit}), kept where espeak-ng's Gujarati
voice reads the word the same, in the notation of the lexicon. {settled} number
words the two read differently are settled by hand, on number words Wiktionary
attests, and two conventions of the attested number words are applied to them:
ડ is ɽ and ચો- is ɔ.
Measured on this run, on every attested row: the two readers agree on
{agreed:,} of {tried:,} words, and {right:,} of those equal Wiktionary's row
({precision:.1%}; the guesser's holdout rate is {guesser:.1%}). On the
{numbers_attested} attested number words they agree on {numbers_agreed} and are
right on {numbers_right} ({precision_numbers:.1%}). On the attested words with
a case or participle ending, what most of the running-text rows are, they agree
on {inflected_agreed} and are right on {inflected_right}
({precision_inflected:.1%}). Never merged into merged.tsv.
Made by scripts/backfill_gujarati.py with {version}.
"""


if __name__ == "__main__":
    raise SystemExit(main())
