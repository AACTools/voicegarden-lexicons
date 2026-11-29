# Coverage ledger

`audit/coverage-ledger.json` has one record per language and says where
each one stands: in the training corpus or not, rows, bundle, whether a
TTS voice's phoneme set has been audited against its lexicon, speakers,
Wiktionary entries. Rebuild with `python3
scripts/build_coverage_ledger.py`, which reads this repository,
Wiktionary's own language table, kaikki's dictionary index, SIL's ISO
tables and two Wikipedia speaker lists, and writes the ledger, this page
and the git-ignored `runs-coverage/`. Built 2026-11-29.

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
| harvestable | not in the corpus; Wiktionary has at least 500 entries | 320 |
| staged | harvested, but not yet in the training corpus | 16 |
| archive | in the corpus, on neither list | 118 |

## Where things stand

- **493 languages tracked: 149 in the corpus** (157 tags; dialect tags
  such as `spa-ES` and `eng-UK` are folded into their base language),
  **17 harvested but not yet in the corpus**, **327 absent.** Of the
  absent: 231 living, 41 proto-languages or Wiktionary-only codes, 40
  historical, 12 extinct, 2 constructed.
- **2 languages in the corpus have a staged lexicon that has grown since
  it was built** (Mandarin Chinese `cmn`, Yue Chinese `yue`): the models
  lack the difference until the next corpus rebuild and retrain.
- **Wiktionary is the practical target list.** It has 471 language
  dictionaries with at least 500 entries; 131 are in the corpus. Of the
  340 that are not, 244 are living languages.
- **But entries are not pronunciations.** Of the 25 living languages
  tried so far with at least 5,000 entries, 17 yielded a lexicon and 8
  carried almost no pronunciations. A harvest is the only way to tell
  which is which; `audit/onboarded.json` records what each one found.
- **Neither Wikipedia speaker list goes below about 50 million
  speakers**, so speaker figures exist for only 37 languages. A list of
  every language with a million speakers is not available under an open
  licence.

## Harvested 2026-11-29

17 languages brought in by `scripts/onboard_batch.py --from-ledger
--min-entries 5000`: Wiktionary's own notation with stress kept, no fold
(none has an audited voice), registered as bundles in `build.py`. They
reach the neural models with the next corpus rebuild and retrain. The
holdout figures are the per-language guesser's, on words it was not
trained on.

| language | code | rows | with a pronunciation, of entries | guesser: exact | sounds wrong (PER) |
|---|---|---|---|---|---|
| Macedonian | `mkd` | 63,424 | 68,444 of 68,930 | 64.3% | 6.7% |
| Japanese | `jpn` | 59,525 | 75,824 of 200,030 | 43.9% | 24.4% |
| Bulgarian | `bul` | 49,115 | 52,130 of 58,435 | 80.5% | 5.6% |
| Belarusian | `bel` | 10,140 | 10,877 of 11,053 | 61.9% | 7.3% |
| Pannonian Rusyn | `rsk` | 8,218 | 9,604 of 9,642 | 49.3% | 10.5% |
| Azerbaijani | `aze` | 6,121 | 7,437 of 16,661 | 30.5% | 15.4% |
| West Circassian | `ady` | 5,107 | 5,462 of 6,343 | 65.1% | 8.5% |
| Assyrian Neo-Aramaic | `aii` | 5,095 | 7,032 of 7,331 | 14.5% | 37.0% |
| Bashkir | `bak` | 2,495 | 2,838 of 3,416 | 51.6% | 12.8% |
| Odia | `ori` | 2,026 | 2,249 of 2,284 | 80.2% | 3.8% |
| Tarifit | `rif` | 1,788 | 1,908 of 18,437 | 57.3% | 17.8% |
| Makasar | `mak` | 1,587 | 2,064 of 7,292 | 35.4% | 14.7% |
| Cornish | `cor` | 1,214 | 1,557 of 8,121 | 11.5% | 31.6% |
| Navajo | `nav` | 1,111 | 1,446 of 25,894 | 60.0% | 11.5% |
| Occitan | `oci` | 1,081 | 1,194 of 7,521 | 14.8% | 43.4% |
| Manx | `glv` | 709 | 814 of 3,627 | 31.4% | 33.4% |
| Uzbek | `uzb` | 521 | 580 of 4,599 | 19.2% | 26.4% |

A low guesser score there is a property of the language or of
Wiktionary's habits, not of the harvest. Syriac and Arabic scripts leave
most vowels unwritten; Occitan and Cornish are transcribed under several
conventions at once. For those the dictionary is what is usable, and
each bundle's note says so.

### Entries, but almost no pronunciations

8 languages with thousands of Wiktionary entries have too few
pronunciations to make a lexicon (under 500 words). Nothing to harvest
here; they need another source.

| language | code | entries | with a pronunciation |
|---|---|---|---|
| Norman | `nrf` | 11,614 | 157 |
| Ladin | `lld` | 6,155 | 32 |
| Ahtna | `aht` | 5,719 | 3 |
| Crimean Tatar | `crh` | 4,783 | 18 |
| Venetan | `vec` | 4,779 | 224 |
| Plautdietsch | `pdt` | 4,689 | 58 |
| Aromanian | `rup` | 4,456 | 220 |
| Cimbrian | `cim` | 4,148 | 31 |

## What is left

### Absent, with the most first-language speakers

Wiktionary holds little or nothing for these. They need another source.

| language | code | first-language speakers (millions) | Wiktionary entries |
|---|---|---|---|
| Egyptian Arabic | `arz` | 83 | 2,075 |
| Levantine Arabic | `apc` | 55 | 1,264 |
| Bhojpuri | `bho` | 53 | none |
| Sudanese Arabic | `apd` | 43 | none |
| Amharic | `amh` | 39 | 3,572 |

### Absent living languages not yet tried, with the most Wiktionary entries

The next harvests. Whether they carry pronunciations is unknown until
tried.

| language | code | first-language speakers (millions) | Wiktionary entries |
|---|---|---|---|
| Latin | `lat` | — | 1,010,281 |
| Translingual | `mul` | — | 107,566 |
| Old Norse | `non` | — | 15,791 |
| Ottoman Turkish | `ota` | — | 15,251 |
| Pali | `pli` | — | 13,037 |
| Old Armenian | `xcl` | — | 12,882 |
| Classical Syriac | `syc` | — | 8,412 |
| Proto-Germanic | `None` | — | 7,791 |
| Old Polish | `None` | — | 7,410 |
| Proto-West Germanic | `None` | — | 7,359 |
| Proto-Slavic | `None` | — | 7,216 |
| Old Church Slavonic | `chu` | — | 5,906 |
| Old Czech | `None` | — | 5,575 |
| Middle French | `frm` | — | 5,441 |
| Classical Nahuatl | `nci` | — | 5,211 |
| Yakut | `sah` | — | 4,912 |
| Kyrgyz | `kir` | — | 4,614 |
| Volapük | `vol` | — | 4,479 |
| Interlingua | `ina` | — | 4,380 |
| Malagasy | `mlg` | — | 4,328 |
| Middle Dutch | `dum` | — | 4,313 |
| Old High German | `goh` | — | 4,286 |
| Proto-Finnic | `None` | — | 4,281 |
| Sundanese | `sun` | — | 4,280 |
| Lower Tanana | `taa` | — | 4,143 |

### In the corpus, but thin

- **Hausa** (`hau`, 1,832 rows): 2,717 Wiktionary entries for about 58
  million first-language speakers.
- **Kannada** (`kan`, 1,707 rows): 3,964 Wiktionary entries for about 44
  million first-language speakers.
- **Wu Chinese** (`wuu`, 12,546 rows): no Wiktionary entries for about
  83 million first-language speakers.

### In the corpus, but staging has grown since it was built

The models hold the corpus rows; the staged lexicon holds more. The
difference reaches the models with the next corpus rebuild and retrain.

| language | code | rows in the corpus | rows in staging now |
|---|---|---|---|
| Mandarin Chinese | `cmn` | 147,289 | 274,813 |
| Yue Chinese | `yue` | 106,230 | 119,920 |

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
