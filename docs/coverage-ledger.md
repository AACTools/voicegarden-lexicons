# Coverage ledger

`audit/coverage-ledger.json` has one record per language and says where
each one stands: in the training corpus or not, rows, bundle, whether a
TTS voice's phoneme set has been audited against its lexicon, speakers,
Wiktionary entries. Rebuild with `python3
scripts/build_coverage_ledger.py`, which reads this repository,
Wiktionary's own language table, kaikki's dictionary index, SIL's ISO
tables and two Wikipedia speaker lists, and writes the ledger, this page
and the git-ignored `runs-coverage/`. Built 2026-11-30.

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
| harvestable | not in the corpus; Wiktionary has at least 500 entries | 238 |
| staged | harvested, but not yet in the training corpus | 98 |
| archive | in the corpus, on neither list | 118 |

## Where things stand

- **493 languages tracked: 149 in the corpus** (157 tags; dialect tags
  such as `spa-ES` and `eng-UK` are folded into their base language),
  **101 harvested but not yet in the corpus**, **243 absent.** Of the
  absent: 161 living, 41 proto-languages or Wiktionary-only codes, 32
  historical, 8 extinct, 0 constructed.
- **2 languages in the corpus have a staged lexicon that has grown since
  it was built** (Mandarin Chinese `cmn`, Yue Chinese `yue`): the models
  lack the difference until the next corpus rebuild and retrain.
- **Wiktionary is the practical target list.** It has 471 language
  dictionaries with at least 500 entries; 131 are in the corpus. Of the
  340 that are not, 244 are living languages.
- **But entries are not pronunciations.** Of the 298 living languages
  tried so far, every one that Wiktionary holds a dictionary of, 101
  yielded a lexicon and 197 too few pronunciations to use. A harvest is
  the only way to tell which is which; `audit/onboarded.json` records
  what each one found.
- **Neither Wikipedia speaker list goes below about 50 million
  speakers**, so speaker figures exist for only 37 languages. A list of
  every language with a million speakers is not available under an open
  licence.

## Harvested 2026-11-29

101 languages brought in by `scripts/onboard_batch.py --from-ledger`:
the living ones first, in two runs on 2026-11-29 (the dictionaries of at
least 5,000 entries, then every other one; kaikki.org keeps none below
about 500), then on 2026-11-30 the historical, extinct and constructed
ones. Wiktionary's own notation with stress kept, no fold (none has an
audited voice), registered as bundles in `build.py` by
`scripts/register_onboarded.py`. They reach the neural models with the
next corpus rebuild and retrain. The holdout figures are the
per-language guesser's, on words it was not trained on.

| language | code | rows | with a pronunciation, of entries | guesser: exact | sounds wrong (PER) |
|---|---|---|---|---|---|
| Latin | `lat` | 72,783 | 85,850 of 893,463 | 61.6% | 8.4% |
| Macedonian | `mkd` | 63,424 | 68,444 of 68,930 | 64.3% | 6.7% |
| Japanese | `jpn` | 59,525 | 75,824 of 200,030 | 43.9% | 24.4% |
| Bulgarian | `bul` | 49,115 | 52,130 of 58,435 | 80.5% | 5.6% |
| Belarusian | `bel` | 10,140 | 10,877 of 11,053 | 61.9% | 7.3% |
| Pannonian Rusyn | `rsk` | 8,218 | 9,604 of 9,642 | 49.3% | 10.5% |
| Azerbaijani | `aze` | 6,121 | 7,437 of 16,661 | 30.5% | 15.4% |
| West Circassian | `ady` | 5,107 | 5,462 of 6,343 | 65.1% | 8.5% |
| Assyrian Neo-Aramaic | `aii` | 5,095 | 7,032 of 7,331 | 14.5% | 37.0% |
| Classical Syriac | `syc` | 2,542 | 3,674 of 3,911 | 18.1% | 34.1% |
| Bashkir | `bak` | 2,495 | 2,838 of 3,416 | 51.6% | 12.8% |
| Emilian | `egl` | 2,433 | 2,620 of 3,364 | 66.4% | 8.4% |
| Classical Nahuatl | `nci` | 2,330 | 2,558 of 4,697 | 24.8% | 22.4% |
| Lao | `lao` | 2,317 | 2,691 of 2,751 | 54.3% | 11.0% |
| Lower Tanana | `taa` | 2,137 | 2,288 of 3,638 | 73.8% | 7.1% |
| Odia | `ori` | 2,026 | 2,249 of 2,284 | 80.2% | 3.8% |
| Ye'kwana | `mch` | 1,965 | 2,108 of 2,109 | 73.5% | 7.2% |
| Tarifit | `rif` | 1,788 | 1,908 of 18,437 | 57.3% | 17.8% |
| Ghomara | `gho` | 1,612 | 1,628 of 1,629 | 79.0% | 5.6% |
| Makasar | `mak` | 1,587 | 2,064 of 7,292 | 35.4% | 14.7% |
| Manchu | `mnc` | 1,562 | 2,053 of 2,660 | 98.7% | 0.2% |
| Kashmiri | `kas` | 1,343 | 1,685 of 2,391 | 59.7% | 20.2% |
| Ubykh | `uby` | 1,332 | 1,383 of 1,398 | 71.6% | 7.7% |
| Ternate | `tft` | 1,264 | 1,447 of 1,544 | 50.8% | 10.7% |
| Cornish | `cor` | 1,214 | 1,557 of 8,121 | 11.5% | 31.6% |
| Udmurt | `udm` | 1,214 | 1,352 of 1,421 | 49.2% | 11.4% |
| Jeju | `jje` | 1,187 | 1,274 of 1,314 | 13.6% | 36.3% |
| Tausug | `tsg` | 1,145 | 1,247 of 1,281 | 84.2% | 2.7% |
| Central Kurdish | `ckb` | 1,118 | 1,164 of 1,453 | 69.6% | 11.6% |
| Navajo | `nav` | 1,111 | 1,446 of 25,894 | 60.0% | 11.5% |
| Occitan | `oci` | 1,081 | 1,194 of 7,521 | 14.8% | 43.4% |
| Marshallese | `mah` | 1,057 | 1,352 of 1,433 | 55.8% | 16.3% |
| Kyrgyz | `kir` | 1,049 | 1,158 of 4,122 | 35.3% | 16.2% |
| Abkhaz | `abk` | 1,048 | 1,061 of 1,681 | 67.3% | 8.3% |
| Dena'ina | `tfn` | 1,043 | 1,118 of 1,269 | 94.2% | 1.0% |
| Old Javanese | `kaw` | 1,022 | 1,338 of 2,348 | 82.4% | 3.2% |
| Volapük | `vol` | 1,008 | 1,014 of 4,166 | 56.0% | 10.1% |
| Egyptian Arabic | `arz` | 991 | 1,297 of 1,575 | 12.0% | 44.7% |
| Khalaj | `klj` | 954 | 1,086 of 2,028 | 33.3% | 19.0% |
| Komi-Zyrian | `kpv` | 953 | 1,131 of 1,162 | 61.7% | 9.6% |
| Xhosa | `xho` | 933 | 986 of 3,463 | 17.0% | 27.0% |
| Breton | `bre` | 929 | 1,007 of 2,336 | 10.9% | 34.7% |
| Piedmontese | `pms` | 918 | 952 of 1,066 | 37.0% | 16.9% |
| East Circassian | `kbd` | 908 | 946 of 1,439 | 64.4% | 9.3% |
| Ligurian | `lij` | 886 | 1,121 of 2,102 | 40.9% | 15.8% |
| Sinhalese | `sin` | 874 | 970 of 1,281 | 40.9% | 22.3% |
| Senhaja de Srair | `sjs` | 849 | 887 of 1,666 | 92.9% | 1.3% |
| Sindhi | `snd` | 846 | 900 of 1,835 | 4.8% | 42.5% |
| Kapampangan | `pam` | 839 | 1,083 of 1,674 | 38.1% | 24.6% |
| Saterland Frisian | `stq` | 836 | 934 of 2,014 | 42.9% | 13.3% |
| Middle Welsh | `wlm` | 836 | 981 of 1,164 | 38.1% | 15.6% |
| Konkani | `kok` | 834 | 876 of 1,298 | 40.5% | 21.5% |
| Kankanaey | `kne` | 827 | 964 of 970 | 29.3% | 18.5% |
| Old Tupi | `tpw` | 821 | 1,066 of 1,563 | 46.3% | 16.6% |
| Romagnol | `rgn` | 815 | 925 of 1,559 | 46.3% | 26.2% |
| West Makian | `mqs` | 807 | 893 of 896 | 35.0% | 20.5% |
| Tashelhit | `shi` | 799 | 960 of 2,188 | 85.0% | 3.5% |
| Eastern Mari | `mhr` | 770 | 990 of 1,409 | 31.6% | 15.2% |
| Kildin Sami | `sjd` | 759 | 812 of 1,549 | 48.6% | 14.2% |
| Old Spanish | `osp` | 750 | 789 of 1,501 | 31.6% | 14.6% |
| Iban | `iba` | 747 | 871 of 1,266 | 45.9% | 16.3% |
| Sranan Tongo | `srn` | 728 | 978 of 1,890 | 52.8% | 11.8% |
| Ket | `ket` | 721 | 974 of 993 | 27.8% | 46.6% |
| Karelian | `krl` | 721 | 794 of 1,171 | 55.6% | 10.7% |
| Nuxalk | `blc` | 713 | 765 of 814 | 69.4% | 7.5% |
| Sardinian | `srd` | 711 | 828 of 1,447 | 52.8% | 12.0% |
| Manx | `glv` | 709 | 814 of 3,627 | 31.4% | 33.4% |
| Akkadian | `akk` | 708 | 759 of 1,353 | 42.9% | 9.3% |
| Sakizaya | `szy` | 696 | 717 of 718 | 71.4% | 7.2% |
| Potawatomi | `pot` | 677 | 833 of 895 | 91.2% | 4.4% |
| Fala | `fax` | 672 | 817 of 931 | 44.1% | 12.7% |
| Chavacano | `cbk` | 670 | 721 of 1,576 | 32.4% | 24.9% |
| Urak Lawoi' | `urk` | 670 | 710 of 714 | 88.2% | 3.2% |
| Cubeo | `cub` | 656 | 669 of 674 | 54.5% | 7.8% |
| Nivkh | `niv` | 644 | 699 of 727 | 96.9% | 0.5% |
| Ainu | `ain` | 630 | 713 of 2,078 | 34.4% | 22.6% |
| Coptic | `cop` | 628 | 767 of 3,300 | 32.3% | 27.1% |
| Yurok | `yur` | 617 | 625 of 632 | 77.4% | 6.3% |
| Central Atlas Tamazight | `tzm` | 615 | 644 of 647 | 87.1% | 3.1% |
| Tunisian Arabic | `aeb` | 606 | 805 of 857 | 13.3% | 40.9% |
| Gun | `guw` | 605 | 785 of 808 | 26.7% | 32.7% |
| Hamer-Banna | `amf` | 602 | 656 of 669 | 90.0% | 3.3% |
| Middle Korean | `okm` | 588 | 635 of 1,033 | 3.4% | 58.9% |
| Tooro | `ttj` | 582 | 655 of 701 | 62.1% | 10.1% |
| Gulf Arabic | `afb` | 573 | 713 of 830 | 0.0% | 46.0% |
| Oromo | `orm` | 554 | 603 of 1,254 | 53.6% | 22.3% |
| Murui Huitoto | `huu` | 548 | 616 of 644 | 77.8% | 5.0% |
| Chechen | `che` | 547 | 587 of 1,133 | 40.7% | 20.2% |
| Gagauz | `gag` | 545 | 689 of 1,110 | 51.9% | 8.4% |
| Turkmen | `tuk` | 545 | 613 of 2,069 | 22.2% | 23.5% |
| Interlingua | `ina` | 542 | 565 of 3,921 | 33.3% | 19.4% |
| Tuvan | `tyv` | 540 | 620 of 910 | 25.9% | 34.1% |
| Gamilaraay | `kld` | 531 | 555 of 625 | 37.0% | 15.0% |
| Neapolitan | `nap` | 530 | 583 of 1,619 | 25.9% | 24.2% |
| Lü | `khb` | 529 | 636 of 738 | 50.0% | 15.2% |
| North Frisian | `frr` | 527 | 559 of 1,546 | 34.6% | 21.0% |
| North Levantine Arabic | `apc` | 522 | 659 of 961 | 11.5% | 39.0% |
| Alemannic German | `gsw` | 522 | 555 of 2,673 | 34.6% | 24.3% |
| Latgalian | `ltg` | 521 | 541 of 609 | 50.0% | 16.9% |
| Uzbek | `uzb` | 521 | 580 of 4,599 | 19.2% | 26.4% |
| Bats | `bbl` | 507 | 521 of 563 | 24.0% | 19.1% |

A low guesser score there is a property of the language or of
Wiktionary's habits, not of the harvest: the Syriac and Arabic scripts
leave most vowels unwritten, Occitan and Cornish are transcribed under
several conventions at once, and a Hangul syllable is one character to
the guesser. For those the dictionary is what is usable, and each
bundle's note says so.

### Entries, but almost no pronunciations

197 languages have a Wiktionary dictionary but too few pronunciations to
make a lexicon (under 500 words). Nothing to harvest here; they need
another source. The largest by number of entries:

| language | code | entries | with a pronunciation |
|---|---|---|---|
| Norman | `nrf` | 11,614 | 157 |
| Old Norse | `non` | 11,403 | 405 |
| Pali | `pli` | 10,706 | 19 |
| Ottoman Turkish | `ota` | 10,016 | 395 |
| Old Armenian | `xcl` | 8,541 | 0 |
| Ladin | `lld` | 6,155 | 32 |
| Ahtna | `aht` | 5,719 | 3 |
| Middle French | `frm` | 4,956 | 80 |
| Crimean Tatar | `crh` | 4,783 | 18 |
| Venetan | `vec` | 4,779 | 224 |
| Plautdietsch | `pdt` | 4,689 | 58 |
| Old Church Slavonic | `chu` | 4,635 | 33 |
| Aromanian | `rup` | 4,456 | 220 |
| Cimbrian | `cim` | 4,148 | 31 |
| Malagasy | `mlg` | 3,912 | 267 |
| Old High German | `goh` | 3,744 | 292 |
| Yakut | `sah` | 3,551 | 379 |
| Sundanese | `sun` | 3,414 | 486 |
| Laz | `lzz` | 3,179 | 300 |
| Ushojo | `ush` | 3,054 | 10 |
| Quechua | `que` | 2,861 | 248 |
| Northern Yukaghir | `ykg` | 2,839 | 8 |
| Franco-Provençal | `frp` | 2,762 | 251 |
| Ladino | `lad` | 2,762 | 216 |
| Prakrit | `pra` | 2,725 | 4 |

and 172 more, all in `audit/onboarded.json`.


## What is left

### Absent, with the most first-language speakers

Wiktionary holds little or nothing for these. They need another source.

| language | code | first-language speakers (millions) | Wiktionary entries |
|---|---|---|---|
| Bhojpuri | `bho` | 53 | none |
| Sudanese Arabic | `apd` | 43 | none |
| Amharic | `amh` | 39 | 3,572 |

### Absent living languages not yet tried, with the most Wiktionary entries

None is left: every living language that Wiktionary holds a dictionary
of has been tried.

The historical, extinct and constructed languages were tried on
2026-11-30: 14 of them yielded a lexicon, Latin (72,783 words) the
largest. 42 with Wiktionary entries were left out: kaikki.org keeps no
dictionary of theirs. None of them has an audited voice, and none is in
the models yet.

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
| Yue Chinese | `yue` | 106,230 | 239,706 |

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
