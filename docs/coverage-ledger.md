# Coverage ledger

`audit/coverage-ledger.json` has one record per language and says where
each one stands: in the training corpus or not, rows, bundle, whether a
TTS voice's phoneme set has been audited against its lexicon, speakers,
Wiktionary entries. Rebuild with `python3
scripts/build_coverage_ledger.py`, which reads this repository,
Wiktionary's own language table, kaikki's dictionary index, SIL's ISO
tables and two Wikipedia speaker lists, and writes the ledger and the
git-ignored `runs-coverage/`. Built 2026-11-29.

It exists because four published languages (Russian, Czech, Catalan,
Swahili) went unnoticed for months: nothing checked that every language
that should be there, was.

## What a record holds

Speakers where a public figure exists; corpus tag and rows; bundle id in
`build.py`; voice audit; Wiktionary entries (senses in the English
Wiktionary extract); a tier; and `thin_on_wiktionary`: at least 10
million first-language speakers but fewer than 5,000 Wiktionary entries.

| tier | meaning | languages |
|---|---|---|
| speakers | on a Wikipedia speaker list | 39 |
| harvestable | not in the corpus; Wiktionary has at least 500 entries | 336 |
| archive | in the corpus, on neither list | 118 |

## Where things stand

- **493 languages tracked, 149 in the corpus** (157 tags; dialect tags
  such as `spa-ES` and `eng-UK` are folded into their base language),
  **344 absent.** Of the absent: 248 living, 41 proto-languages or
  Wiktionary-only codes, 40 historical, 12 extinct, 2 constructed.
- **Wiktionary is the practical target list.** It has 471 language
  dictionaries with at least 500 entries; 131 are in the corpus. Of the
  340 that are not, 244 are living languages and **25 have at least
  5,000 entries**: the cheapest harvests.
- **Neither Wikipedia speaker list goes below about 50 million
  speakers**, so speaker figures exist for only 37 languages. A list of
  every language with a million speakers is not available under an open
  licence.

### Absent, with the most first-language speakers

These need a source other than Wiktionary: it holds little or nothing
for them.

| language | code | first-language speakers (millions) | Wiktionary entries |
|---|---|---|---|
| Japanese | `jpn` | 124 | 237,987 |
| Egyptian Arabic | `arz` | 83 | 2,075 |
| Levantine Arabic | `apc` | 55 | 1,264 |
| Bhojpuri | `bho` | 53 | none |
| Sudanese Arabic | `apd` | 43 | none |
| Amharic | `amh` | 39 | 3,572 |

### Absent, with the most Wiktionary entries

The harvest order for the existing kaikki pipeline. Each needs the usual
convention fold and voice audit.

| language | code | first-language speakers (millions) | Wiktionary entries |
|---|---|---|---|
| Japanese | `jpn` | 124 | 237,987 |
| Macedonian | `mkd` | — | 76,803 |
| Bulgarian | `bul` | — | 76,441 |
| Navajo | `nav` | — | 28,585 |
| Azerbaijani | `aze` | — | 23,171 |
| Tarifit | `rif` | — | 19,615 |
| Belarusian | `bel` | — | 17,112 |
| Pannonian Rusyn | `rsk` | — | 14,837 |
| Norman | `nrf` | — | 12,365 |
| Assyrian Neo-Aramaic | `aii` | — | 12,102 |
| Cornish | `cor` | — | 9,646 |
| Makasar | `mak` | — | 9,576 |
| Ladin | `lld` | — | 8,461 |
| Occitan | `oci` | — | 8,181 |
| West Circassian | `ady` | — | 7,793 |
| Ahtna | `aht` | — | 6,396 |
| Aromanian | `rup` | — | 5,710 |
| Cimbrian | `cim` | — | 5,641 |
| Venetan | `vec` | — | 5,593 |
| Crimean Tatar | `crh` | — | 5,590 |
| Plautdietsch | `pdt` | — | 5,537 |
| Manx | `glv` | — | 5,383 |
| Bashkir | `bak` | — | 5,309 |
| Uzbek | `uzb` | — | 5,267 |
| Odia | `ori` | — | 5,111 |

### In the corpus, but thin

- **Hausa** (`hau`, 1,832 rows): 2,717 Wiktionary entries for about 58
  million first-language speakers.
- **Kannada** (`kan`, 1,707 rows): 3,964 Wiktionary entries for about 44
  million first-language speakers.
- **Wu Chinese** (`wuu`, 12,546 rows): no Wiktionary entries for about
  83 million first-language speakers.

### Carried, but small

50 corpus languages are on neither speaker list and have fewer than
5,000 Wiktionary entries (the ledger lists them). They are in the
models, but with that little data the models cannot be good at them, and
a per-language scorecard has to say so.

## Caveats

- Speaker figures are approximations from Wikipedia; Wiktionary counts
  are senses in the English Wiktionary extract, not entries with a
  pronunciation.
- A language is in the corpus when its ISO code or a recorded alias
  matches a corpus tag. Aliases carry a confidence and a note. The two
  guesses: Punjabi to `pan`, Chinese to `cmn`.
- A voice audit covers 30 of the 149 corpus languages. For the rest the
  lexicon is a dictionary, not yet a TTS input.
