#!/usr/bin/env python3
"""Build voicegarden-lexicons bundles + manifest.

Per language: download the source lexicon, convert to floravox TSV,
compile with floravox-fst-compile, package a tar.gz with metadata, and
emit the lexicons.json manifest entry (with SHA-256).

Usage:
  python build.py [--langs de,fr] [--out dist] [--version v1]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

FLORAVOX_TAG = os.environ.get("FLORAVOX_TAG", "v0.8.5")

PAIRS_NOTICE = """P2P convention pairs (sherpa-onnx 2.x espeak-orphaned models)
p2p-espeak.tsv: the pronunciations of this lexicon aligned with CMUDict
  (BSD-2-Clause-like) converted ARPABET->IPA in the piper/espeak
  convention: decomposed diphthongs, the rhotic split, function words
  destressed. Built by scripts/build_p2p_pairs.py espeak.
p2p-misaki.tsv: the pronunciations of this lexicon aligned with the
  kokoro multi-lang bundled lexicon-us-en.txt (Apache-2.0), misaki
  convention. Built by scripts/build_p2p_pairs.py misaki, and re-keyed
  to this lexicon's notation when the notation changed (v0.7.0).
Format: the lexicon's pronunciation with | between its tokens, a TAB,
  then the pronunciation in the target convention. Duplicate source
  sequences keep the first occurrence. Rows of this lexicon that are
  not in the table have no conversion.
Consumed by rust-tts-wrapper's sherpa engine (auto lexicon generation
  for espeak-orphaned models, AACTools/rust-tts-wrapper#66).
"""

# Language table: code -> (source kind, pypi package or None for core
# gruut, bcp47-ish, license string, source url for provenance).
ROOT = Path(__file__).parent

# License labels carry TWO layers (issue #1): the gruut-lang package
# scaffolding is MIT (Michael Hansen), but the LEXICON DATA inside
# derives from Wiktionary via Kyubyong/pron_dictionaries (which
# extracts from Wiktionary dumps and declares no license of its own).
# The defensible data license is CC BY-SA (Wiktionary's grant).
# Confirmed chain (pron_dictionaries prebuilt): de es fr it pt ru.
# ca cs fa nl sv sw: inspected 2026-11 (issue #3) — the packaged
# lexicons carry Wiktionary-extraction fingerprints (affix lemmas
# '-ák'/'-procentig', "'s-Gravenhage" compounds, conjugation-table
# forms + 'word(2)' homograph keys, loanword entries); no upstream
# statement exists in the sdists themselves. Labelled CC BY-SA with
# the inspection recorded here and in docs/sherpa-coverage.md.
# en: gruut core package; provenance under separate audit.
LANGUAGES: dict[str, dict] = {
    "ca": {"pkg": "gruut-lang-ca", "bcp47": "ca",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "name": "Catalan"},
    "cs": {"pkg": "gruut-lang-cs", "bcp47": "cs",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "name": "Czech"},
    "de": None,  # moved to EXTRAS: built from the staging union (gruut's rows
                 # with WikiPron's for the words it lacks), which the expanded
                 # `deu` was already built from
    "en": None,  # moved to EXTRAS: rebuilt by scripts/build_english_accents.py from
                 # Wiktionary's US-labelled IPA with gruut's en-US lexicon behind
                 # it (see EXTRAS["en"] and docs/english-accents.md)
    "es": {"pkg": "gruut-lang-es", "bcp47": "es-ES",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "name": "Spanish"},
    "fa": None,  # moved to EXTRAS: the staging union, as `de` and `fr`
    "fr": None,  # moved to EXTRAS: the staging union, as `de` and `fa`
    "it": None,  # moved to EXTRAS: built from the staging union (gruut +
                # WikiPron fills) — audits 0.004% vs it_IT-dii-high
    "nl": None,  # moved to EXTRAS: built from the staging union — audits
                # 0.000% vs nl_NL-alex-medium
    "pt": {"pkg": "gruut-lang-pt", "bcp47": "pt-PT",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "name": "Portuguese"},
    "ru": {"pkg": "gruut-lang-ru", "bcp47": "ru-RU",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "name": "Russian"},
    "sv": None,  # moved to EXTRAS: gruut-lang-sv carries Swedish tone
                 # marks the voices cannot consume — built from the folded
                 # staging union instead (see EXTRAS["sv"])
    "sw": {"pkg": "gruut-lang-sw", "bcp47": "sw",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "name": "Swahili"},
}

# English by accent (scripts/build_english_accents.py, docs/english-accents.md):
# one lexicon per accent, each from the pronunciations Wiktionary labels for it.
# English alternates / extras (not gruut).
EXTRAS: dict[str, dict] = {
    "en": {
        "kind": "staging",
        "bcp47": "en-US",
        "license": "CC-BY-SA-4.0 (data: Wiktionary, kaikki and WikiPron) + MIT (gruut rows)",
        "name": "English (US)",
        "path": "staging/eng-US/merged.tsv", "kaikki": True,
        # for lookup only, never in merged.tsv: the British rows of words the
        # lexicon lacks, converted, kept where espeak-ng agrees (scripts/backfill_english.py)
        "extra_paths": ["staging/eng-US/backfill.tsv"],
        # convention pair tables for sherpa-onnx 2.x espeak-orphaned English voices,
        # keyed on this lexicon's own pronunciation strings (scripts/build_p2p_pairs.py;
        # rebuilt for the v0.7.0 notation, see docs/english-accents.md)
        "p2p_pairs": ["staging/eng-US/p2p-espeak.tsv", "staging/eng-US/p2p-misaki.tsv"],
        "source": "kaikki:English (English Wiktionary extraction, US-labelled IPA) + gruut 2.0.0 en-us",
        "note": "Wiktionary's US-labelled IPA in one notation, primary stress before the vowel; gruut's en-US "
           "lexicon in front of it for every word it has, one dictionary and one convention. Holdout "
           "guesser: g2p 57% exact, 12.7% PER; p2g 7.5% exact. Behind the lexicon, for lookup only, 3,390 "
           "words backfilled: the British pronunciation converted by rule, kept where espeak-ng agrees "
           "(right in 90.4% of attested words; scripts/backfill_english.py)."},
    "en-GB": {
        "kind": "staging",
        "bcp47": "en-GB",
        "license": "CC-BY-SA-4.0 (data: Wiktionary, kaikki and WikiPron) + MIT (tooling)",
        "name": "English (UK)",
        "path": "staging/eng-UK/merged.tsv", "kaikki": True,
        # for lookup only, never in merged.tsv (scripts/backfill_english.py)
        "extra_paths": ["staging/eng-UK/backfill.tsv"],
        "source": "kaikki:English (English Wiktionary extraction, UK-labelled IPA) + WikiPron en_UK rows",
        "note": "Wiktionary's UK-labelled IPA, unlabelled pronunciations whose notation is British, and for the "
           "rest the stress of the American row by syllable position (counted apart in "
           "staging/eng-UK/english-accents.json). Holdout guesser: g2p 45% exact, 15.9% PER; p2g 6.3% exact. "
           "Behind the lexicon, for lookup only, 42,989 words backfilled: the American pronunciation converted "
           "by rule, kept where espeak-ng agrees (right in 90.8% of attested words; scripts/backfill_english.py)."},
    "en-AU": {"kind": "staging", "bcp47": "en-AU", "name": "English (Australia)",
              "path": "staging/eng-AU/merged.tsv", "kaikki": True,
              "source": "kaikki:English (Australian-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 36% exact, 21.2% PER; p2g 9% "
              "exact. docs/english-accents.md."},
    "en-NZ": {"kind": "staging", "bcp47": "en-NZ", "name": "English (New Zealand)",
              "path": "staging/eng-NZ/merged.tsv", "kaikki": True,
              "source": "kaikki:English (New Zealand-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 47% exact, 18.7% PER; p2g 10% "
              "exact. docs/english-accents.md."},
    "en-CA": {"kind": "staging", "bcp47": "en-CA", "name": "English (Canada)",
              "path": "staging/eng-CA/merged.tsv", "kaikki": True,
              "source": "kaikki:English (Canada-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 29% exact, 21.5% PER; p2g 8% "
              "exact. docs/english-accents.md."},
    "en-Scotland": {"kind": "staging", "bcp47": "en-Scotland", "name": "English (Scotland)",
                    "path": "staging/eng-Scotland/merged.tsv", "kaikki": True,
                    "source": "kaikki:English (Scotland-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 35% exact, 21.5% PER; p2g 7% "
              "exact. docs/english-accents.md."},
    "en-IN": {"kind": "staging", "bcp47": "en-IN", "name": "English (India)",
              "path": "staging/eng-IN/merged.tsv", "kaikki": True,
              "source": "kaikki:English (India-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 10% exact, 40.7% PER; p2g 6% "
              "exact. docs/english-accents.md."},
    "en-IE": {"kind": "staging", "bcp47": "en-IE", "name": "English (Ireland)",
              "path": "staging/eng-IE/merged.tsv", "kaikki": True,
              "source": "kaikki:English (Ireland-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 28% exact, 28.8% PER; p2g 11% "
              "exact. docs/english-accents.md."},
    "en-SG": {"kind": "staging", "bcp47": "en-SG", "name": "English (Singapore)",
              "path": "staging/eng-SG/merged.tsv", "kaikki": True,
              "source": "kaikki:English (Singapore-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 9% exact, 55.6% PER; p2g 9% "
              "exact. docs/english-accents.md."},
    "en-ZA": {"kind": "staging", "bcp47": "en-ZA", "name": "English (South Africa)",
              "path": "staging/eng-ZA/merged.tsv", "kaikki": True,
              "source": "kaikki:English (South Africa-labelled IPA)", "note": "Only the words Wiktionary labels for this accent, in the accent's own notation: a dictionary for "
              "looking words up, too small to guess from. Holdout guesser: g2p 0% exact, 39.9% PER; p2g 0% "
              "exact. docs/english-accents.md."},
    "en-cmudict": {
        "kind": "cmudict",
        "bcp47": "en-US",
        "license": "BSD-2-Clause-like (CMUDict)",
        "name": "English (CMUDict, ARPABET→IPA)",
        "url": "https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict",
        # the lexicon converts ARPABET→IPA (examples/arpabet) before
        # training, so the WFST now emits the bundle's own IPA — the
        # original reason for shipping without one (ARPABET mismatch)
        # is gone. Trained on the converted rows.
    },
    # WikiPron-harvested locales (issue #5): broad-phonemic scrapes of
    # Wiktionary, CC BY-SA 4.0. Bundles keyed to the piper voice locale
    # codes so the fetcher resolves them by bcp47 prefix. Training FSTs
    # and holdout metrics live in staging/<iso3>/ (harvest_and_train).
    "af": {"kind": "staging", "bcp47": "af", "name": "Afrikaans",
           "path": "staging/afr/merged.tsv", "wikipron": True,
           "source": "wikipron:afr_latn_broad_filtered.tsv + kaikki fill",
           "note": "folded (scripts/fold_afrikaans.py): chi->x, ɦ->h, "
                   "ʋ->v, glide breves; kaikki Afrikaans fill (97.1% "
                   "agreement on shared words, scripts/fold_kaikki_fill.py) "
                   "adds 230 words; 0.434% drop vs the mimic3-af voice"},
    "cy": {"kind": "staging", "bcp47": "cy", "name": "Welsh",
           "path": "staging/cym/merged.tsv", "wikipron": True,
           "source": "wikipron:cym_latn_broad.tsv",
           "note": "folded (scripts/fold_welsh.py): voiceless sonorants "
                   "-> plain; 0.014% drop vs cy_GB-bu_tts"},
    "et": {"kind": "staging", "bcp47": "et", "name": "Estonian",
           "path": "staging/est/merged.tsv", "wikipron": True,
           "source": "wikipron:est_latn_broad.tsv + CV28 alignment fill (CC0)",
           "note": "wikipron primary (Q1/Q2/Q3 quantity marks kept) + "
                   "cv-fill: 32,799 words attested >=2x across the 28,359 "
                   "validated clips of Common Voice Scripted Speech 28.0, "
                   "pronounced by MFA's Phonetisaurus G2P trained on the "
                   "seed itself (the 1,055 shared words 100% identical), "
                   "aligned with an acoustic model trained on a 15k-clip "
                   "slice (scripts/align_cv_locale.sh); the dictionary "
                   "answers 15.7% of that corpus's words and 85.3% with the "
                   "fill; g2p exact 85.4% -> 92.0% on held-out rows. The "
                   "fill's rows are machine-generated: the G2P wrote the "
                   "pronunciations, the audio only timed them "
                   "(docs/data-sources.md, Mozilla Data Collective "
                   "downloads)"},
    "eu": {"kind": "staging", "bcp47": "eu", "name": "Basque",
           "path": "staging/eus/merged.tsv", "wikipron": True,
           "source": "wikipron:eus_latn_broad.tsv"},
    "ga": {"kind": "staging", "bcp47": "ga", "name": "Irish",
           "path": "staging/gle/merged.tsv", "wikipron": True,
           "source": "wikipron:gle_latn_broad.tsv"},
    "gu": {"kind": "staging", "bcp47": "gu", "name": "Gujarati",
           "path": "staging/guj/merged.tsv", "wikipron": True,
           "source": "wikipron:guj_gujr_broad.tsv + kaikki fill",
           # for lookup only, never in merged.tsv: the number words and the
           # common words of running text Wiktionary lacks, kept where two
           # independent readers agree (scripts/backfill_gujarati.py)
           "extra_paths": ["staging/guj/backfill.tsv"],
           "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling) + "
                      "Apache-2.0 (lookup-only rows: phonemizer of YashDayani/gujarati-tts)",
           "more_sources": [
               "also in this lexicon: 116 words from kaikki.org's extraction of the English "
               "Wiktionary (https://kaikki.org/dictionary/, CC BY-SA 4.0, (c) Wiktionary "
               "contributors) — the fill behind guj_gujr_broad.tsv, scripts/harvest_kaikki.py "
               "--fit; 98.3% identical to WikiPron's rows on the words both hold",
               "lookup-only rows: 38 of Gujarati's numbers 0-99 and 3,319 words of running text "
               "that Wiktionary lacks, read by the phonemizer of YashDayani/gujarati-tts "
               "(Apache-2.0, https://github.com/YashDayani/gujarati-tts) and kept where espeak-ng "
               "reads the word the same; made by scripts/backfill_gujarati.py."],
           "note": "Behind the lexicon, for lookup only, 38 number words (0-99 as CLDR spells them) "
                   "and 3,319 words of running text (the most frequent the lexicon lacks in the "
                   "whole Gujarati Wikipedia): read alike by two rule-based readers, right in 86% "
                   "of the attested number words and 92% of the attested inflected words on which "
                   "they agree. The dictionary covers 24.5% of that text; these rows cover 38% more "
                   "(scripts/backfill_gujarati.py)."},
    "hr": {"kind": "staging", "bcp47": "hr", "name": "Croatian (Latin script)",
           "path": "staging/hbs/lexicon-hr.tsv", "wikipron": True,
           "source": "wikipron:hbs_latn_broad_filtered.tsv",
           "note": "Serbo-Croatian pitch accents folded to plain vowels "
                   "(scripts/fold_serbian.py) — 0.000% drop vs the sr voice "
                   "inventory; audit via scripts/audit_voice_tokens.py"},
    "sr": {"kind": "staging", "bcp47": "sr", "name": "Serbian (Cyrillic script)",
           "path": "staging/hbs/lexicon-sr.tsv", "wikipron": True,
           "source": "wikipron:hbs_cyrl_broad_filtered.tsv",
           "note": "pitch accents folded (scripts/fold_serbian.py); "
                   "0.000% drop vs piper-sr_RS-serbski_institut-medium"},
    "ku": {"kind": "staging", "bcp47": "ku", "name": "Kurdish (Kurmanji, Latin script)",
           "path": "staging/kur/merged.tsv", "wikipron": True,
           "source": "wikipron:kmr_latn_broad.tsv + kaikki fill",
           "small": "thin extraction (2,291 words) — WFST carries most words",
           "note": "raw scrape needed no convention fold — 0.000% drop vs "
                   "piper-ku_TR-berfin_renas-medium (one pron-side fix: a "
                   "stray í phone in one word, see merge-strategy.txt). "
                   "kaikki Northern Kurdish fills 427 words (97.6% "
                   "agreement on shared)"},
    "tn": {"kind": "staging", "bcp47": "tn", "name": "Tswana",
           "path": "staging/tsn/merged.tsv",
           "license": "CC0-1.0 (data: VoxCommunis alignments of Common Voice 20) + MIT (tooling)",
           "source": "voxcommunis:tn_cvu_textgrids20_acoustic20 (CV 20 validated, 4.3 h)",
           "small": "alignment-harvested vocabulary (1,974 words) — WFST carries most words",
           "note": "words attested >=2x in CV-validated audio, cvu G2P "
                   "pronunciations folded to the voice inventory "
                   "(scripts/fold_tswana.py): aspiration stripped, i-merger, "
                   "zh->sh — 0.000% drop vs mimic3-tn_ZA-google-nwu_low"},
    "kk": {"kind": "staging", "bcp47": "kk", "name": "Kazakh",
           "path": "staging/kaz/merged.tsv", "wikipron": True,
           "source": "wikipron:kaz_cyrl_broad.tsv + kaikki fill",
           "note": "kaikki fill grew the scrape 669 -> 2,196 words; "
                   "conventions folded (scripts/fold_kazakh.py): glide "
                   "breves, tongue-position marks, aspiration stripped — "
                   "the kk voices' inventories carry none"},
    "ko": {"kind": "staging", "bcp47": "ko", "name": "Korean",
           "path": "staging/kor/merged.tsv", "kaikki": True,
           "source": "kaikki:Korean (English Wiktionary extraction)",
           "note": "folded to the voice's conventions (scripts/fold_korean.py): "
                   "narrow vowels to the espeak set, laryngeal contrasts "
                   "(aspirated/fortis/unreleased) merged to plain — the ko "
                   "voice family's token inventory distinguishes none of "
                   "them. Validated against mimic3-ko_KO-kss tokens.txt "
                   "(0.13% corpus drop)"},
    "lb": {"kind": "staging", "bcp47": "lb", "name": "Luxembourgish",
           "path": "staging/ltz/merged.tsv", "wikipron": True,
           "source": "wikipron:ltz_latn_broad.tsv"},
    "lv": {"kind": "staging", "bcp47": "lv", "name": "Latvian",
           "path": "staging/lav/merged.tsv", "kaikki": True,
           "source": "kaikki:Latvian (English Wiktionary extraction) + CV27 alignment fill (CC0)",
           "note": "kaikki primary (pitch-accented/macrone vowels folded, "
                   "scripts/fold_latvian.py) + cv-fill: words attested >=2x "
                   "across the FULL 199,630-clip CV-27 validated corpus "
                   "(1.28m aligned word instances), pronounced by MFA's "
                   "Phonetisaurus G2P trained on the seed itself (100% "
                   "agreement on the 881 shared words), aligned with an "
                   "acoustic model trained on a 15k-clip slice, folded per "
                   "scripts/fold_latvian_cvfill.py; 0.015% drop vs "
                   "lv_LV-aivars on the fill, 0.023% merged; g2p exact "
                   "38.6% -> 83.3%. The fill's rows are machine-generated: "
                   "the G2P wrote the pronunciations, the audio only timed "
                   "them (docs/data-sources.md, Mozilla Data Collective "
                   "downloads)"},
    "lt": {"kind": "staging", "bcp47": "lt", "name": "Lithuanian",
           "path": "staging/lit/merged.tsv", "wikipron": True,
           "source": "wikipron:lit_latn_broad.tsv + kaikki fill",
           "note": "kaikki fill grew the scrape 437 -> 25,432 words "
                   "(scripts/fold_lithuanian.py aligns conventions); the "
                   "only lt voice is a coqui grapheme model — bundle "
                   "serves G2P/P2G lookup, not TTS provisioning"},
    "ml": {"kind": "staging", "bcp47": "ml", "name": "Malayalam",
           "path": "staging/mal/merged.tsv", "wikipron": True,
           "source": "wikipron:mal_mlym_broad.tsv",
           "note": "folded (scripts/fold_malayalam.py): ä->aː, ʱ->ʰ, "
                   "dentals; 0.021% drop vs ml_IN-arjun"},
    "mt": {"kind": "staging", "bcp47": "mt", "name": "Maltese",
           "path": "staging/mlt/merged.tsv", "wikipron": True,
           "source": "wikipron:mlt_latn_broad_filtered.tsv"},
    "no": {"kind": "staging", "bcp47": "no", "name": "Norwegian (Bokmål)",
           "path": "staging/nob/merged.tsv", "wikipron": True,
           "source": "wikipron:nob_latn_broad_filtered.tsv + kaikki fill",
           "note": "tonal accents and rhotic/aspiration notation synonyms "
                   "folded (scripts/fold_norwegian.py); kaikki "
                   "Norwegian Bokmal fill (88.9% agreement on shared words, "
                   "scripts/fold_kaikki_fill.py) adds 7,993 words; 0.009% "
                   "drop vs no_NO-talesyntese; the expanded 'nob' bundle "
                   "(bcp47 nb) carries the distilled superset"},
    "ka": {"kind": "staging", "bcp47": "ka", "name": "Georgian",
           "path": "staging/kat/merged.tsv", "kaikki": True,
           "source": "kaikki:Georgian (English Wiktionary extraction)",
           "note": "folded to the voices' broad conventions "
                   "(scripts/fold_georgian.py): vowels ɑ ɛ ɔ, plain stop "
                   "series (ejectives/labialization merged — the piper ka "
                   "voices' token inventories do not distinguish them); "
                   "2,637 multi-word keys dropped 2026-12-25, which no "
                   "per-token lookup reaches"},
    "hu": {"kind": "staging", "bcp47": "hu", "name": "Hungarian",
           "path": "staging/hun/merged.tsv", "kaikki": True,
           "source": "kaikki:Hungarian (English Wiktionary extraction)"},
    "sq": {"kind": "staging", "bcp47": "sq", "name": "Albanian",
           "path": "staging/sqi/merged.tsv", "wikipron": True,
           "source": "wikipron:sqi_latn_broad.tsv"},
    "ne": {"kind": "staging", "bcp47": "ne", "name": "Nepali",
           "path": "staging/nep/merged.tsv", "kaikki": True,
           "source": "kaikki:Nepali (English Wiktionary extraction)",
           "small": "thin extraction (2,097 words) — WFST carries most words",
           "note": "folded (scripts/fold_nepali.py): aspiration as ʰ "
                   "tokens, nasal vowels as vowel+̃ — both verified in the "
                   "ne voices' phoneme inventories; 0.05% drop vs "
                   "ne_NP-google-medium"},
    "uk": {"kind": "staging", "bcp47": "uk", "name": "Ukrainian",
           "path": "staging/ukr/merged.tsv", "kaikki": True,
           "source": "kaikki:Ukrainian (English Wiktionary extraction)",
           "note": "folded (scripts/fold_ukrainian.py): glide breves to "
                   "j/w per espeak convention; 0.004% drop vs "
                   "uk_UA-lada — the ukrainian_tts voice is grapheme-based "
                   "(Cyrillic tokens) and needs no lexicon"},
    "vi": {"kind": "staging", "bcp47": "vi", "name": "Vietnamese (Hanoi)",
           "path": "staging/vie/merged.tsv", "kaikki": True,
           "source": "kaikki:Vietnamese (English Wiktionary extraction)",
           "note": "Chao tone letters folded to the espeak tone digits "
                   "(scripts/fold_vietnamese.py; ngang=1 huyền=2 sắc=3 "
                   "hỏi=4 ngã=5 nặng=6, per espeak's ph_vietnam phoneme "
                   "definitions — tone 7 is the clause-final ngang "
                   "variant, not lexical); 0.010% drop vs vi_VN-vais1000. "
                   "22,035 multi-word keys dropped 2026-12-25 "
                   "(28,662 -> 6,627 rows): no per-token lookup reaches "
                   "a key with a space"},
    "it": {"kind": "staging", "bcp47": "it-IT",
           "name": "Italian",
           "path": "staging/ita/merged.tsv",
           "source": "gruut-lang-it 2.0.1 (PyPI) + WikiPron fills via staging",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "note": "staging union (91,133 rows: WikiPron primary, gruut "
                   "fills) — 0.004% drop vs it_IT-dii-high; the gruut-only "
                   "build measured 52.3% WFST exact, the union trains "
                   "stronger"},
    "nl": {"kind": "staging", "bcp47": "nl-NL",
           "name": "Dutch",
           "path": "staging/nld/merged.tsv",
           "source": "gruut-lang-nl 2.0.2 (PyPI) + WikiPron fills via staging",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "note": "staging union (70,493 rows) — 0.000% drop vs "
                   "nl_NL-alex-medium"},
    "de": {"kind": "staging", "bcp47": "de-DE",
           "name": "German",
           "path": "staging/deu/merged.tsv",
           "source": "gruut-lang-de (PyPI) + WikiPron fills via staging",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "note": "staging union (306,939 rows: gruut's rows with WikiPron "
                   "fills for the words it lacks, row for row the lexicon "
                   "the expanded `deu` bundle carries) — the gruut-only "
                   "build was 277,912 rows, which left the words Wiktionary "
                   "has and gruut lacks out of the base bundle (#14)"},
    "fa": {"kind": "staging", "bcp47": "fa",
           "name": "Persian",
           "path": "staging/fas/merged.tsv",
           "source": "gruut-lang-fa (PyPI) + WikiPron fills via staging",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "note": "staging union (54,964 rows), the lexicon the expanded "
                   "`fas` bundle carries — the gruut-only build was 47,143 "
                   "rows (#14)"},
    "fr": {"kind": "staging", "bcp47": "fr-FR",
           "name": "French",
           "path": "staging/fra/merged.tsv",
           "source": "gruut-lang-fr (PyPI) + WikiPron fills via staging",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "note": "staging union (148,851 rows), the lexicon the expanded "
                   "`fra` bundle carries — the gruut-only build was 90,114 "
                   "rows (#14)"},
    "yue": {"kind": "staging", "bcp47": "yue", "name": "Cantonese (Han script)",
            "path": "staging/yue/merged.tsv", "wikipron": True,
            "source": "wikipron:yue_hani_standard_broad.tsv + unihan.tsv + cccanto.tsv",
            "license": "CC-BY-SA-4.0 (data: Wiktionary) + CC-BY-SA-3.0 (data: CC-Canto) + Unicode License V3 (data: Unihan) + MIT (package)",
            "train_params": {"order": 3, "iters": 6, "gmax": 2, "pmax": 2},
            "more_sources": [
                "also in this lexicon: 13,682 single characters read from Unihan 18.0.0 kCantonese "
                "(staging/yue/unihan.tsv). Unicode License V3, https://www.unicode.org/license.txt",
                "also in this lexicon: 119,786 words from CC-Canto (Pleco Software, 2015 and 2017), in both\n"
                "  spellings (staging/yue/cccanto.tsv). CC BY-SA 3.0,\n"
                "  https://creativecommons.org/licenses/by-sa/3.0/ ; the licence lines are in LICENSE.cccanto"],
            "note": "Han WFST needs low n-gram order: order-7 hit 30% "
                    "exact / 64% coverage at 19 MB; order-3 reaches 46.3% "
                    "exact / 89.3% coverage on this lexicon (38.5% / 88.4% "
                    "at 11 MB before the fill; 35.0% / 79.0% with the Unihan "
                    "characters alone, which a WFST cannot read unless it has "
                    "seen the character). RUNTIME caveat: floravox-g2p caps "
                    "its search at 65,536 pops — measured through the shipped "
                    "runtime before the fill, yue decoded 68% of OOV words, "
                    "and char-wise dictionary fallback completes the ladder. "
                    "CC-Canto agrees with the Wiktionary rows on 91.9% of the "
                    "words both have; it writes no changed tones (3.9% of the "
                    "Wiktionary rows carry one) and its readings date from "
                    "2015. For characters Unihan is the weaker source: on "
                    "1,687 of the 16,209 characters the lexicon had, its "
                    "reading is one Wiktionary does not list (Mandarin: 614 of "
                    "20,106). 25 broken rows of the scrape are repaired in "
                    "staging/yue/manual.tsv. docs/chinese-readings.md"},
    "sv": {"kind": "staging", "bcp47": "sv-SE",
           "name": "Swedish",
           "path": "staging/swe/merged.tsv",
           "source": "gruut-lang-sv 2.0.1 (PyPI) + WikiPron fills via staging",
           "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
           "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
           "note": "built from the folded staging union, NOT the raw gruut "
                   "pack: gruut-lang-sv marks Swedish pitch accents with "
                   "tone digits the sv voices cannot consume (12,063 rows, "
                   "58.9% word-drop). scripts/fold_swedish.py + the "
                   "variants merge; audited vs sv_SE-alma"},
    "zh": {"kind": "staging", "bcp47": "zh-CN",
           "name": "Mandarin Chinese (Han script, traditional and simplified)",
           "path": "staging/cmn/merged.tsv", "wikipron": True,
           "source": "wikipron:cmn_hani_standard_broad.tsv (folded) + unihan.tsv + cedict.tsv",
           "license": "CC-BY-SA-4.0 (data: Wiktionary, CC-CEDICT) + Unicode License V3 (data: Unihan) + MIT (package)",
           "train_params": {"order": 3, "iters": 6, "gmax": 2, "pmax": 2},
           "more_sources": [
               "also in this lexicon: 24,245 single characters read from Unihan 18.0.0 kMandarin "
               "(staging/cmn/unihan.tsv).\n"
               "  Unicode License V3, https://www.unicode.org/license.txt",
               "also in this lexicon: 103,253 words from CC-CEDICT (2026-11-29), in both spellings "
               "(staging/cmn/cedict.tsv).\n"
               "  CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/"],
           "note": "Chao tone contours + sandhi folded to espeak tone digits (scripts/fold_mandarin.py); "
           "0.0004% drop vs piper-zh_CN-huayan-medium (digit words excluded). Five rows of the scrape "
           "that carried a character where a syllable should be are repaired in staging/cmn/manual.tsv, "
           "and one with a syllable missing its sounds is dropped. Han WFST needs low order: order-3 "
           "reaches 55.2% exact / 84.0% coverage at 24 MB on this lexicon (53.8% exact at 13 MB before "
           "the fill). P2G exact is low by nature here: a single-character reading has about 30 "
           "spellings in this lexicon. RUNTIME caveat: floravox-g2p caps its search at 65,536 pops — "
           "measured through the shipped runtime before the fill, zh decoded 95% of OOV words; "
           "char-wise dictionary fallback completes the ladder, and with Unihan nearly every character "
           "has an entry. A reading is one reading of a character, not always the one a word needs. "
           "docs/chinese-readings.md"},
    # Wiktionary languages onboarded 2026-11-29 by scripts/onboard_language.py
    # (docs/coverage-ledger.md): 17 languages, each with its measured
    # holdout guesser score in the note. No fold: with Wiktionary as the only
    # source its notation is the language's own, and none has an audited voice.
    "ady": {"kind": "staging", "bcp47": "ady", "name": "West Circassian",
           "path": "staging/ady/merged.tsv", "kaikki": True,
           "source": "kaikki:West Circassian (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 65% exact, 8.5% PER; p2g 8% exact."},
    "aii": {"kind": "staging", "bcp47": "aii", "name": "Assyrian Neo-Aramaic",
           "path": "staging/aii/merged.tsv", "kaikki": True,
           "source": "kaikki:Assyrian Neo-Aramaic (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 14% exact, 37.0% PER; p2g 0% exact. The guesser is weak here (g2p 14% exact): the Syriac script leaves most vowels unwritten, as Arabic and Hebrew do; use the dictionary tier."},
    "az": {"kind": "staging", "bcp47": "az", "name": "Azerbaijani",
           "path": "staging/aze/merged.tsv", "kaikki": True,
           "source": "kaikki:Azerbaijani (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 30% exact, 15.4% PER; p2g 5% exact."},
    "ba": {"kind": "staging", "bcp47": "ba", "name": "Bashkir",
           "path": "staging/bak/merged.tsv", "kaikki": True,
           "source": "kaikki:Bashkir (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 52% exact, 12.8% PER; p2g 2% exact."},
    "be": {"kind": "staging", "bcp47": "be", "name": "Belarusian",
           "path": "staging/bel/merged.tsv", "kaikki": True,
           "source": "kaikki:Belarusian (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 62% exact, 7.3% PER; p2g 13% exact."},
    "bg": {"kind": "staging", "bcp47": "bg", "name": "Bulgarian",
           "path": "staging/bul/merged.tsv", "kaikki": True,
           "source": "kaikki:Bulgarian (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 80% exact, 5.6% PER; p2g 40% exact."},
    "kw": {"kind": "staging", "bcp47": "kw", "name": "Cornish",
           "path": "staging/cor/merged.tsv", "kaikki": True,
           "source": "kaikki:Cornish (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 12% exact, 31.6% PER; p2g 3% exact. The guesser is weak here (g2p 12% exact): several Cornish spelling systems share this lexicon."},
    "gv": {"kind": "staging", "bcp47": "gv", "name": "Manx",
           "path": "staging/glv/merged.tsv", "kaikki": True,
           "source": "kaikki:Manx (English Wiktionary extraction)",
           "small": "thin extraction (709 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 31% exact, 33.4% PER; p2g 6% exact. The guesser is weak here (g2p 31% exact) and the lexicon is small."},
    "ja": {"kind": "staging", "bcp47": "ja", "name": "Japanese",
           "path": "staging/jpn/merged.tsv", "kaikki": True,
           "source": "kaikki:Japanese (English Wiktionary extraction)",
           "train_params": {"order": 3, "iters": 6, "gmax": 2, "pmax": 2},
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 44% exact, 24.4% PER; p2g 1% exact. Han and kana: the trainer uses a low n-gram order (order 3: 48% exact at 6 MB against 44% at 31 MB); readings of a kanji depend on the word, so unseen words are hard."},
    "mak": {"kind": "staging", "bcp47": "mak", "name": "Makasar",
           "path": "staging/mak/merged.tsv", "kaikki": True,
           "source": "kaikki:Makasar (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 35% exact, 14.7% PER; p2g 8% exact."},
    "mk": {"kind": "staging", "bcp47": "mk", "name": "Macedonian",
           "path": "staging/mkd/merged.tsv", "kaikki": True,
           "source": "kaikki:Macedonian (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 64% exact, 6.7% PER; p2g 27% exact."},
    "nv": {"kind": "staging", "bcp47": "nv", "name": "Navajo",
           "path": "staging/nav/merged.tsv", "kaikki": True,
           "source": "kaikki:Navajo (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 60% exact, 11.5% PER; p2g 0% exact."},
    "oc": {"kind": "staging", "bcp47": "oc", "name": "Occitan",
           "path": "staging/oci/merged.tsv", "kaikki": True,
           "source": "kaikki:Occitan (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 15% exact, 43.4% PER; p2g 2% exact. The guesser is weak here (g2p 15% exact): Wiktionary transcribes Occitan under several dialect conventions at once (b and β, a final r kept or dropped)."},
    "or": {"kind": "staging", "bcp47": "or", "name": "Odia",
           "path": "staging/ori/merged.tsv", "kaikki": True,
           "source": "kaikki:Odia (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 80% exact, 3.8% PER; p2g 0% exact."},
    "rif": {"kind": "staging", "bcp47": "rif", "name": "Tarifit",
           "path": "staging/rif/merged.tsv", "kaikki": True,
           "source": "kaikki:Tarifit (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 57% exact, 17.8% PER; p2g 1% exact."},
    "rsk": {"kind": "staging", "bcp47": "rsk", "name": "Pannonian Rusyn",
           "path": "staging/rsk/merged.tsv", "kaikki": True,
           "source": "kaikki:Pannonian Rusyn (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 49% exact, 10.5% PER; p2g 19% exact."},
    "uz": {"kind": "staging", "bcp47": "uz", "name": "Uzbek",
           "path": "staging/uzb/merged.tsv", "kaikki": True,
           "source": "kaikki:Uzbek (English Wiktionary extraction)",
           "small": "thin extraction (521 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 19% exact, 26.4% PER; p2g 4% exact. The guesser is weak here (g2p 19% exact) and the lexicon is small."},
    # Harvested 2026-11-29 by scripts/onboard_batch.py from the coverage ledger and
    # registered by scripts/register_onboarded.py: each note holds the measured
    # holdout score, and what the review found where something had to be said.
    "egl": {"kind": "staging", "bcp47": "egl", "name": "Emilian",
           "path": "staging/egl/merged.tsv", "kaikki": True,
           "source": "kaikki:Emilian (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 66% exact, 8.4% PER; p2g 2% exact."},
    "lo": {"kind": "staging", "bcp47": "lo", "name": "Lao",
           "path": "staging/lao/merged.tsv", "kaikki": True,
           "source": "kaikki:Lao (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 54% exact, 11.0% PER; p2g 11% exact."},
    "taa": {"kind": "staging", "bcp47": "taa", "name": "Lower Tanana",
           "path": "staging/taa/merged.tsv", "kaikki": True,
           "source": "kaikki:Lower Tanana (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 74% exact, 7.1% PER; p2g 5% exact."},
    "mch": {"kind": "staging", "bcp47": "mch", "name": "Ye'kwana",
           "path": "staging/mch/merged.tsv", "kaikki": True,
           "source": "kaikki:Ye'kwana (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 74% exact, 7.2% PER; p2g 2% exact."},
    "gho": {"kind": "staging", "bcp47": "gho", "name": "Ghomara",
           "path": "staging/gho/merged.tsv", "kaikki": True,
           "source": "kaikki:Ghomara (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 79% exact, 5.6% PER; p2g 27% exact."},
    "mnc": {"kind": "staging", "bcp47": "mnc", "name": "Manchu",
           "path": "staging/mnc/merged.tsv", "kaikki": True,
           "source": "kaikki:Manchu (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 99% exact, 0.2% PER; p2g 1% exact."},
    "ks": {"kind": "staging", "bcp47": "ks", "name": "Kashmiri",
           "path": "staging/kas/merged.tsv", "kaikki": True,
           "source": "kaikki:Kashmiri (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 60% exact, 20.2% PER; p2g 31% exact. Two scripts share this lexicon (Perso-Arabic and Devanagari)."},
    "tft": {"kind": "staging", "bcp47": "tft", "name": "Ternate",
           "path": "staging/tft/merged.tsv", "kaikki": True,
           "source": "kaikki:Ternate (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 51% exact, 10.7% PER; p2g 6% exact."},
    "udm": {"kind": "staging", "bcp47": "udm", "name": "Udmurt",
           "path": "staging/udm/merged.tsv", "kaikki": True,
           "source": "kaikki:Udmurt (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 49% exact, 11.4% PER; p2g 15% exact."},
    "jje": {"kind": "staging", "bcp47": "jje", "name": "Jeju",
           "path": "staging/jje/merged.tsv", "kaikki": True,
           "source": "kaikki:Jeju (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 14% exact, 36.3% PER; p2g 0% exact. Hangul syllables are single characters to the guesser, which with this few words cannot generalise between them (g2p 14% exact)."},
    "tsg": {"kind": "staging", "bcp47": "tsg", "name": "Tausug",
           "path": "staging/tsg/merged.tsv", "kaikki": True,
           "source": "kaikki:Tausug (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 84% exact, 2.7% PER; p2g 0% exact."},
    "ckb": {"kind": "staging", "bcp47": "ckb", "name": "Central Kurdish",
           "path": "staging/ckb/merged.tsv", "kaikki": True,
           "source": "kaikki:Central Kurdish (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 70% exact, 11.6% PER; p2g 0% exact."},
    "mh": {"kind": "staging", "bcp47": "mh", "name": "Marshallese",
           "path": "staging/mah/merged.tsv", "kaikki": True,
           "source": "kaikki:Marshallese (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 56% exact, 16.3% PER; p2g 19% exact."},
    "ky": {"kind": "staging", "bcp47": "ky", "name": "Kyrgyz",
           "path": "staging/kir/merged.tsv", "kaikki": True,
           "source": "kaikki:Kyrgyz (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 35% exact, 16.2% PER; p2g 2% exact."},
    "ab": {"kind": "staging", "bcp47": "ab", "name": "Abkhaz",
           "path": "staging/abk/merged.tsv", "kaikki": True,
           "source": "kaikki:Abkhaz (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 67% exact, 8.3% PER; p2g 0% exact."},
    "tfn": {"kind": "staging", "bcp47": "tfn", "name": "Dena'ina",
           "path": "staging/tfn/merged.tsv", "kaikki": True,
           "source": "kaikki:Dena'ina (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 94% exact, 1.0% PER; p2g 10% exact."},
    "arz": {"kind": "staging", "bcp47": "arz", "name": "Egyptian Arabic",
           "path": "staging/arz/merged.tsv", "kaikki": True,
           "source": "kaikki:Egyptian Arabic (English Wiktionary extraction)",
           "small": "thin extraction (991 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 12% exact, 44.7% PER; p2g 4% exact. The guesser is weak here (g2p 12% exact): the Arabic script leaves most vowels unwritten, as for every Arabic variety; use the dictionary tier."},
    "klj": {"kind": "staging", "bcp47": "klj", "name": "Khalaj",
           "path": "staging/klj/merged.tsv", "kaikki": True,
           "source": "kaikki:Khalaj (English Wiktionary extraction)",
           "small": "thin extraction (954 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 33% exact, 19.0% PER; p2g 4% exact."},
    "kpv": {"kind": "staging", "bcp47": "kpv", "name": "Komi-Zyrian",
           "path": "staging/kpv/merged.tsv", "kaikki": True,
           "source": "kaikki:Komi-Zyrian (English Wiktionary extraction)",
           "small": "thin extraction (953 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 62% exact, 9.6% PER; p2g 0% exact."},
    "xh": {"kind": "staging", "bcp47": "xh", "name": "Xhosa",
           "path": "staging/xho/merged.tsv", "kaikki": True,
           "source": "kaikki:Xhosa (English Wiktionary extraction)",
           "small": "thin extraction (933 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 17% exact, 27.0% PER; p2g 4% exact. Wiktionary writes Xhosa stress as an acute accent on the vowel and breathy vowels with a diaeresis below; 180 distinct symbols in 933 words, so the guesser is weak (g2p 17% exact)."},
    "br": {"kind": "staging", "bcp47": "br", "name": "Breton",
           "path": "staging/bre/merged.tsv", "kaikki": True,
           "source": "kaikki:Breton (English Wiktionary extraction)",
           "small": "thin extraction (929 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 11% exact, 34.7% PER; p2g 0% exact. The guesser is weak here (g2p 11% exact): several dialect conventions share this lexicon."},
    "pms": {"kind": "staging", "bcp47": "pms", "name": "Piedmontese",
           "path": "staging/pms/merged.tsv", "kaikki": True,
           "source": "kaikki:Piedmontese (English Wiktionary extraction)",
           "small": "thin extraction (918 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 37% exact, 16.9% PER; p2g 6% exact."},
    "kbd": {"kind": "staging", "bcp47": "kbd", "name": "East Circassian",
           "path": "staging/kbd/merged.tsv", "kaikki": True,
           "source": "kaikki:East Circassian (English Wiktionary extraction)",
           "small": "thin extraction (908 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 64% exact, 9.3% PER; p2g 4% exact."},
    "lij": {"kind": "staging", "bcp47": "lij", "name": "Ligurian",
           "path": "staging/lij/merged.tsv", "kaikki": True,
           "source": "kaikki:Ligurian (English Wiktionary extraction)",
           "small": "thin extraction (886 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 41% exact, 15.8% PER; p2g 4% exact."},
    "si": {"kind": "staging", "bcp47": "si", "name": "Sinhalese",
           "path": "staging/sin/merged.tsv", "kaikki": True,
           "source": "kaikki:Sinhalese (English Wiktionary extraction)",
           "small": "thin extraction (874 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 41% exact, 22.3% PER; p2g 0% exact."},
    "sd": {"kind": "staging", "bcp47": "sd", "name": "Sindhi",
           "path": "staging/snd/merged.tsv", "kaikki": True,
           "source": "kaikki:Sindhi (English Wiktionary extraction)",
           "small": "thin extraction (846 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 5% exact, 42.5% PER; p2g 19% exact. Two scripts share this lexicon (Perso-Arabic and Devanagari); the guesser is weak (g2p 5% exact)."},
    "pam": {"kind": "staging", "bcp47": "pam", "name": "Kapampangan",
           "path": "staging/pam/merged.tsv", "kaikki": True,
           "source": "kaikki:Kapampangan (English Wiktionary extraction)",
           "small": "thin extraction (839 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 38% exact, 24.6% PER; p2g 14% exact."},
    "stq": {"kind": "staging", "bcp47": "stq", "name": "Saterland Frisian",
           "path": "staging/stq/merged.tsv", "kaikki": True,
           "source": "kaikki:Saterland Frisian (English Wiktionary extraction)",
           "small": "thin extraction (836 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 43% exact, 13.3% PER; p2g 5% exact."},
    "kok": {"kind": "staging", "bcp47": "kok", "name": "Konkani",
           "path": "staging/kok/merged.tsv", "kaikki": True,
           "source": "kaikki:Konkani (English Wiktionary extraction)",
           "small": "thin extraction (834 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 40% exact, 21.5% PER; p2g 5% exact."},
    "kne": {"kind": "staging", "bcp47": "kne", "name": "Kankanaey",
           "path": "staging/kne/merged.tsv", "kaikki": True,
           "source": "kaikki:Kankanaey (English Wiktionary extraction)",
           "small": "thin extraction (827 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 29% exact, 18.5% PER; p2g 7% exact."},
    "tpw": {"kind": "staging", "bcp47": "tpw", "name": "Old Tupi",
           "path": "staging/tpw/merged.tsv", "kaikki": True,
           "source": "kaikki:Old Tupi (English Wiktionary extraction)",
           "small": "thin extraction (821 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 46% exact, 16.6% PER; p2g 2% exact."},
    "rgn": {"kind": "staging", "bcp47": "rgn", "name": "Romagnol",
           "path": "staging/rgn/merged.tsv", "kaikki": True,
           "source": "kaikki:Romagnol (English Wiktionary extraction)",
           "small": "thin extraction (815 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 46% exact, 26.2% PER; p2g 15% exact."},
    "mqs": {"kind": "staging", "bcp47": "mqs", "name": "West Makian",
           "path": "staging/mqs/merged.tsv", "kaikki": True,
           "source": "kaikki:West Makian (English Wiktionary extraction)",
           "small": "thin extraction (807 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 35% exact, 20.5% PER; p2g 2% exact."},
    "shi": {"kind": "staging", "bcp47": "shi", "name": "Tashelhit",
           "path": "staging/shi/merged.tsv", "kaikki": True,
           "source": "kaikki:Tashelhit (English Wiktionary extraction)",
           "small": "thin extraction (799 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 85% exact, 3.5% PER; p2g 2% exact."},
    "mhr": {"kind": "staging", "bcp47": "mhr", "name": "Eastern Mari",
           "path": "staging/mhr/merged.tsv", "kaikki": True,
           "source": "kaikki:Eastern Mari (English Wiktionary extraction)",
           "small": "thin extraction (770 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 32% exact, 15.2% PER; p2g 3% exact."},
    "sjd": {"kind": "staging", "bcp47": "sjd", "name": "Kildin Sami",
           "path": "staging/sjd/merged.tsv", "kaikki": True,
           "source": "kaikki:Kildin Sami (English Wiktionary extraction)",
           "small": "thin extraction (759 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 49% exact, 14.2% PER; p2g 0% exact."},
    "iba": {"kind": "staging", "bcp47": "iba", "name": "Iban",
           "path": "staging/iba/merged.tsv", "kaikki": True,
           "source": "kaikki:Iban (English Wiktionary extraction)",
           "small": "thin extraction (747 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 46% exact, 16.3% PER; p2g 3% exact."},
    "srn": {"kind": "staging", "bcp47": "srn", "name": "Sranan Tongo",
           "path": "staging/srn/merged.tsv", "kaikki": True,
           "source": "kaikki:Sranan Tongo (English Wiktionary extraction)",
           "small": "thin extraction (728 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 53% exact, 11.8% PER; p2g 11% exact."},
    "ket": {"kind": "staging", "bcp47": "ket", "name": "Ket",
           "path": "staging/ket/merged.tsv", "kaikki": True,
           "source": "kaikki:Ket (English Wiktionary extraction)",
           "small": "thin extraction (721 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 28% exact, 46.6% PER; p2g 0% exact. The guesser is weak here (g2p 28% exact, 47% PER)."},
    "krl": {"kind": "staging", "bcp47": "krl", "name": "Karelian",
           "path": "staging/krl/merged.tsv", "kaikki": True,
           "source": "kaikki:Karelian (English Wiktionary extraction)",
           "small": "thin extraction (721 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 56% exact, 10.7% PER; p2g 0% exact."},
    "blc": {"kind": "staging", "bcp47": "blc", "name": "Nuxalk",
           "path": "staging/blc/merged.tsv", "kaikki": True,
           "source": "kaikki:Nuxalk (English Wiktionary extraction)",
           "small": "thin extraction (713 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 69% exact, 7.5% PER; p2g 3% exact."},
    "sc": {"kind": "staging", "bcp47": "sc", "name": "Sardinian",
           "path": "staging/srd/merged.tsv", "kaikki": True,
           "source": "kaikki:Sardinian (English Wiktionary extraction)",
           "small": "thin extraction (711 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 53% exact, 12.0% PER; p2g 3% exact."},
    "szy": {"kind": "staging", "bcp47": "szy", "name": "Sakizaya",
           "path": "staging/szy/merged.tsv", "kaikki": True,
           "source": "kaikki:Sakizaya (English Wiktionary extraction)",
           "small": "thin extraction (696 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 71% exact, 7.2% PER; p2g 0% exact."},
    "pot": {"kind": "staging", "bcp47": "pot", "name": "Potawatomi",
           "path": "staging/pot/merged.tsv", "kaikki": True,
           "source": "kaikki:Potawatomi (English Wiktionary extraction)",
           "small": "thin extraction (677 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 91% exact, 4.4% PER; p2g 6% exact."},
    "fax": {"kind": "staging", "bcp47": "fax", "name": "Fala",
           "path": "staging/fax/merged.tsv", "kaikki": True,
           "source": "kaikki:Fala (English Wiktionary extraction)",
           "small": "thin extraction (672 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 44% exact, 12.7% PER; p2g 6% exact."},
    "cbk": {"kind": "staging", "bcp47": "cbk", "name": "Chavacano",
           "path": "staging/cbk/merged.tsv", "kaikki": True,
           "source": "kaikki:Chavacano (English Wiktionary extraction)",
           "small": "thin extraction (670 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 32% exact, 24.9% PER; p2g 6% exact."},
    "urk": {"kind": "staging", "bcp47": "urk", "name": "Urak Lawoi'",
           "path": "staging/urk/merged.tsv", "kaikki": True,
           "source": "kaikki:Urak Lawoi' (English Wiktionary extraction)",
           "small": "thin extraction (670 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 88% exact, 3.2% PER; p2g 0% exact."},
    "cub": {"kind": "staging", "bcp47": "cub", "name": "Cubeo",
           "path": "staging/cub/merged.tsv", "kaikki": True,
           "source": "kaikki:Cubeo (English Wiktionary extraction)",
           "small": "thin extraction (656 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 54% exact, 7.8% PER; p2g 3% exact."},
    "niv": {"kind": "staging", "bcp47": "niv", "name": "Nivkh",
           "path": "staging/niv/merged.tsv", "kaikki": True,
           "source": "kaikki:Nivkh (English Wiktionary extraction)",
           "small": "thin extraction (644 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 97% exact, 0.5% PER; p2g 0% exact."},
    "ain": {"kind": "staging", "bcp47": "ain", "name": "Ainu",
           "path": "staging/ain/merged.tsv", "kaikki": True,
           "source": "kaikki:Ainu (English Wiktionary extraction)",
           "small": "thin extraction (630 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 34% exact, 22.6% PER; p2g 34% exact. Two scripts share this lexicon (Latin and katakana)."},
    "tzm": {"kind": "staging", "bcp47": "tzm", "name": "Central Atlas Tamazight",
           "path": "staging/tzm/merged.tsv", "kaikki": True,
           "source": "kaikki:Central Atlas Tamazight (English Wiktionary extraction)",
           "small": "thin extraction (615 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 87% exact, 3.1% PER; p2g 0% exact."},
    "aeb": {"kind": "staging", "bcp47": "aeb", "name": "Tunisian Arabic",
           "path": "staging/aeb/merged.tsv", "kaikki": True,
           "source": "kaikki:Tunisian Arabic (English Wiktionary extraction)",
           "small": "thin extraction (606 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 13% exact, 40.9% PER; p2g 7% exact. The guesser is weak here (g2p 13% exact): the Arabic script leaves most vowels unwritten, as for every Arabic variety; use the dictionary tier."},
    "guw": {"kind": "staging", "bcp47": "guw", "name": "Gun",
           "path": "staging/guw/merged.tsv", "kaikki": True,
           "source": "kaikki:Gun (English Wiktionary extraction)",
           "small": "thin extraction (605 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 27% exact, 32.7% PER; p2g 23% exact."},
    "amf": {"kind": "staging", "bcp47": "amf", "name": "Hamer-Banna",
           "path": "staging/amf/merged.tsv", "kaikki": True,
           "source": "kaikki:Hamer-Banna (English Wiktionary extraction)",
           "small": "thin extraction (602 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 90% exact, 3.3% PER; p2g 0% exact."},
    "ttj": {"kind": "staging", "bcp47": "ttj", "name": "Tooro",
           "path": "staging/ttj/merged.tsv", "kaikki": True,
           "source": "kaikki:Tooro (English Wiktionary extraction)",
           "small": "thin extraction (582 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 62% exact, 10.1% PER; p2g 7% exact."},
    "afb": {"kind": "staging", "bcp47": "afb", "name": "Gulf Arabic",
           "path": "staging/afb/merged.tsv", "kaikki": True,
           "source": "kaikki:Gulf Arabic (English Wiktionary extraction)",
           "small": "thin extraction (573 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 0% exact, 46.0% PER; p2g 0% exact. The guesser is weak here (g2p 0% exact): the Arabic script leaves most vowels unwritten, as for every Arabic variety; use the dictionary tier. It gets nothing right on held-out words although it reproduces the words it was trained on: every held-out word has an unwritten vowel it cannot guess."},
    "om": {"kind": "staging", "bcp47": "om", "name": "Oromo",
           "path": "staging/orm/merged.tsv", "kaikki": True,
           "source": "kaikki:Oromo (English Wiktionary extraction)",
           "small": "thin extraction (554 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 54% exact, 22.3% PER; p2g 4% exact."},
    "huu": {"kind": "staging", "bcp47": "huu", "name": "Murui Huitoto",
           "path": "staging/huu/merged.tsv", "kaikki": True,
           "source": "kaikki:Murui Huitoto (English Wiktionary extraction)",
           "small": "thin extraction (548 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 78% exact, 5.0% PER; p2g 0% exact."},
    "ce": {"kind": "staging", "bcp47": "ce", "name": "Chechen",
           "path": "staging/che/merged.tsv", "kaikki": True,
           "source": "kaikki:Chechen (English Wiktionary extraction)",
           "small": "thin extraction (547 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 41% exact, 20.2% PER; p2g 0% exact."},
    "gag": {"kind": "staging", "bcp47": "gag", "name": "Gagauz",
           "path": "staging/gag/merged.tsv", "kaikki": True,
           "source": "kaikki:Gagauz (English Wiktionary extraction)",
           "small": "thin extraction (545 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 52% exact, 8.4% PER; p2g 4% exact."},
    "tk": {"kind": "staging", "bcp47": "tk", "name": "Turkmen",
           "path": "staging/tuk/merged.tsv", "kaikki": True,
           "source": "kaikki:Turkmen (English Wiktionary extraction)",
           "small": "thin extraction (545 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 22% exact, 23.5% PER; p2g 0% exact. The guesser is weak here (g2p 22% exact): Wiktionary's IPA does not follow the spelling consistently."},
    "tyv": {"kind": "staging", "bcp47": "tyv", "name": "Tuvan",
           "path": "staging/tyv/merged.tsv", "kaikki": True,
           "source": "kaikki:Tuvan (English Wiktionary extraction)",
           "small": "thin extraction (540 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 26% exact, 34.1% PER; p2g 4% exact."},
    "kld": {"kind": "staging", "bcp47": "kld", "name": "Gamilaraay",
           "path": "staging/kld/merged.tsv", "kaikki": True,
           "source": "kaikki:Gamilaraay (English Wiktionary extraction)",
           "small": "thin extraction (531 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 37% exact, 15.0% PER; p2g 4% exact."},
    "nap": {"kind": "staging", "bcp47": "nap", "name": "Neapolitan",
           "path": "staging/nap/merged.tsv", "kaikki": True,
           "source": "kaikki:Neapolitan (English Wiktionary extraction)",
           "small": "thin extraction (530 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 26% exact, 24.2% PER; p2g 0% exact."},
    "khb": {"kind": "staging", "bcp47": "khb", "name": "Lü",
           "path": "staging/khb/merged.tsv", "kaikki": True,
           "source": "kaikki:Lü (English Wiktionary extraction)",
           "small": "thin extraction (529 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 50% exact, 15.2% PER; p2g 12% exact."},
    "frr": {"kind": "staging", "bcp47": "frr", "name": "North Frisian",
           "path": "staging/frr/merged.tsv", "kaikki": True,
           "source": "kaikki:North Frisian (English Wiktionary extraction)",
           "small": "thin extraction (527 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 35% exact, 21.0% PER; p2g 4% exact."},
    "apc": {"kind": "staging", "bcp47": "apc", "name": "Levantine Arabic",
           "path": "staging/apc/merged.tsv", "kaikki": True,
           "source": "kaikki:North Levantine Arabic (English Wiktionary extraction)",
           "small": "thin extraction (522 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 12% exact, 39.0% PER; p2g 0% exact. The guesser is weak here (g2p 12% exact): the Arabic script leaves most vowels unwritten, as for every Arabic variety; use the dictionary tier."},
    "gsw": {"kind": "staging", "bcp47": "gsw", "name": "Alemannic German",
           "path": "staging/gsw/merged.tsv", "kaikki": True,
           "source": "kaikki:Alemannic German (English Wiktionary extraction)",
           "small": "thin extraction (522 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 35% exact, 24.3% PER; p2g 0% exact."},
    "ltg": {"kind": "staging", "bcp47": "ltg", "name": "Latgalian",
           "path": "staging/ltg/merged.tsv", "kaikki": True,
           "source": "kaikki:Latgalian (English Wiktionary extraction)",
           "small": "thin extraction (521 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 50% exact, 16.9% PER; p2g 0% exact."},
    "bbl": {"kind": "staging", "bcp47": "bbl", "name": "Bats",
           "path": "staging/bbl/merged.tsv", "kaikki": True,
           "source": "kaikki:Bats (English Wiktionary extraction)",
           "small": "thin extraction (507 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 24% exact, 19.1% PER; p2g 4% exact."},
    # Harvested 2026-11-29 by scripts/onboard_batch.py from the coverage ledger and
    # registered by scripts/register_onboarded.py: each note holds the measured
    # holdout score, and what the review found where something had to be said.
    "la": {"kind": "staging", "bcp47": "la", "name": "Latin",
           "path": "staging/lat/merged.tsv", "kaikki": True,
           "source": "kaikki:Latin (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 62% exact, 8.4% PER; p2g 27% exact. A historical language in Wiktionary's classification."},
    "syc": {"kind": "staging", "bcp47": "syc", "name": "Classical Syriac",
           "path": "staging/syc/merged.tsv", "kaikki": True,
           "source": "kaikki:Classical Syriac (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 18% exact, 34.1% PER; p2g 4% exact. The guesser is weak here (g2p 18% exact): the Syriac script leaves most vowels unwritten, as Arabic and Hebrew do; use the dictionary tier. A historical language in Wiktionary's classification."},
    "nci": {"kind": "staging", "bcp47": "nci", "name": "Classical Nahuatl",
           "path": "staging/nci/merged.tsv", "kaikki": True,
           "source": "kaikki:Classical Nahuatl (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 25% exact, 22.4% PER; p2g 10% exact. The guesser is weak here (g2p 25% exact): Wiktionary marks stress two ways in Classical Nahuatl, with ˈ and with an acute accent. A historical language in Wiktionary's classification."},
    "uby": {"kind": "staging", "bcp47": "uby", "name": "Ubykh",
           "path": "staging/uby/merged.tsv", "kaikki": True,
           "source": "kaikki:Ubykh (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 72% exact, 7.7% PER; p2g 3% exact. A extinct language in Wiktionary's classification."},
    "kaw": {"kind": "staging", "bcp47": "kaw", "name": "Old Javanese",
           "path": "staging/kaw/merged.tsv", "kaikki": True,
           "source": "kaikki:Old Javanese (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 82% exact, 3.2% PER; p2g 6% exact. A historical language in Wiktionary's classification."},
    "vo": {"kind": "staging", "bcp47": "vo", "name": "Volapük",
           "path": "staging/vol/merged.tsv", "kaikki": True,
           "source": "kaikki:Volapük (English Wiktionary extraction)",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 56% exact, 10.1% PER; p2g 4% exact. A constructed language in Wiktionary's classification."},
    "sjs": {"kind": "staging", "bcp47": "sjs", "name": "Senhaja de Srair",
           "path": "staging/sjs/merged.tsv", "kaikki": True,
           "source": "kaikki:Senhaja de Srair (English Wiktionary extraction)",
           "small": "thin extraction (849 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 93% exact, 1.3% PER; p2g 24% exact. A extinct language in Wiktionary's classification."},
    "wlm": {"kind": "staging", "bcp47": "wlm", "name": "Middle Welsh",
           "path": "staging/wlm/merged.tsv", "kaikki": True,
           "source": "kaikki:Middle Welsh (English Wiktionary extraction)",
           "small": "thin extraction (836 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 38% exact, 15.6% PER; p2g 14% exact. A historical language in Wiktionary's classification."},
    "osp": {"kind": "staging", "bcp47": "osp", "name": "Old Spanish",
           "path": "staging/osp/merged.tsv", "kaikki": True,
           "source": "kaikki:Old Spanish (English Wiktionary extraction)",
           "small": "thin extraction (750 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 32% exact, 14.6% PER; p2g 3% exact. A historical language in Wiktionary's classification."},
    "akk": {"kind": "staging", "bcp47": "akk", "name": "Akkadian",
           "path": "staging/akk/merged.tsv", "kaikki": True,
           "source": "kaikki:Akkadian (English Wiktionary extraction)",
           "small": "thin extraction (708 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 43% exact, 9.3% PER; p2g 3% exact. A historical language in Wiktionary's classification."},
    "cop": {"kind": "staging", "bcp47": "cop", "name": "Coptic",
           "path": "staging/cop/merged.tsv", "kaikki": True,
           "source": "kaikki:Coptic (English Wiktionary extraction)",
           "small": "thin extraction (628 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 32% exact, 27.1% PER; p2g 10% exact. A extinct language in Wiktionary's classification."},
    "yur": {"kind": "staging", "bcp47": "yur", "name": "Yurok",
           "path": "staging/yur/merged.tsv", "kaikki": True,
           "source": "kaikki:Yurok (English Wiktionary extraction)",
           "small": "thin extraction (617 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 77% exact, 6.3% PER; p2g 10% exact. A extinct language in Wiktionary's classification."},
    "okm": {"kind": "staging", "bcp47": "okm", "name": "Middle Korean",
           "path": "staging/okm/merged.tsv", "kaikki": True,
           "source": "kaikki:Middle Korean (English Wiktionary extraction)",
           "small": "thin extraction (588 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 3% exact, 58.9% PER; p2g 0% exact. The guesser cannot work here (g2p 3% exact): Wiktionary's IPA for Middle Korean is a romanisation with accent marks, not phones. A historical language in Wiktionary's classification."},
    "ia": {"kind": "staging", "bcp47": "ia", "name": "Interlingua",
           "path": "staging/ina/merged.tsv", "kaikki": True,
           "source": "kaikki:Interlingua (English Wiktionary extraction)",
           "small": "thin extraction (542 words) — the dictionary carries these words",
           "note": "Wiktionary's own notation, stress kept; no fold (no audited voice). Holdout guesser: g2p 33% exact, 19.4% PER; p2g 11% exact. A constructed language in Wiktionary's classification."},
    "ara": {
        "kind": "staging", "bcp47": "ar", "name": "Arabic",
        "path": "staging/ara/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/ara/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "ben-Rarh": {
        "kind": "staging", "bcp47": "bn", "name": "Bengali (Rarh)",
        "path": "staging/ben-Rarh/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/ben-Rarh/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "dan": {
        "kind": "staging", "bcp47": "da", "name": "Danish",
        "path": "staging/dan/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/dan/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "ell": {
        "kind": "staging", "bcp47": "el", "name": "Greek",
        "path": "staging/ell/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/ell/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "fin": {
        "kind": "staging", "bcp47": "fi", "name": "Finnish",
        "path": "staging/fin/merged.tsv",
        "wikipron": True, "kaikki": True,
        "source": "WikiPron scrape of Wiktionary with kaikki.org fills of Wiktionary, via staging/fin/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron and kaikki) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "heb": {
        "kind": "staging", "bcp47": "he", "name": "Hebrew",
        "path": "staging/heb/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/heb/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "hin": {
        "kind": "staging", "bcp47": "hi", "name": "Hindi",
        "path": "staging/hin/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/hin/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "ind": {
        "kind": "staging", "bcp47": "id", "name": "Indonesian",
        "path": "staging/ind/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/ind/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "isl": {
        "kind": "staging", "bcp47": "is", "name": "Icelandic",
        "path": "staging/isl/merged.tsv",
        "wikipron": True, "kaikki": True,
        "source": "WikiPron scrape of Wiktionary with kaikki.org fills of Wiktionary, via staging/isl/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron and kaikki) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "nob": {
        "kind": "staging", "bcp47": "nb", "name": "Norwegian Bokmal",
        "path": "staging/nob/merged.tsv",
        "wikipron": True, "kaikki": True,
        "source": "WikiPron scrape of Wiktionary with kaikki.org fills of Wiktionary, via staging/nob/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron and kaikki) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "pol": {
        "kind": "staging", "bcp47": "pl", "name": "Polish",
        "path": "staging/pol/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/pol/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "ron": {
        "kind": "staging", "bcp47": "ro", "name": "Romanian",
        "path": "staging/ron/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/ron/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "slk": {
        "kind": "staging", "bcp47": "sk", "name": "Slovak",
        "path": "staging/slk/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/slk/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "slv": {
        "kind": "staging", "bcp47": "sl", "name": "Slovenian",
        "path": "staging/slv/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/slv/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "tam": {
        "kind": "staging", "bcp47": "ta", "name": "Tamil",
        "path": "staging/tam/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/tam/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "tur": {
        "kind": "staging", "bcp47": "tr", "name": "Turkish",
        "path": "staging/tur/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/tur/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    "urd": {
        "kind": "staging", "bcp47": "ur", "name": "Urdu",
        "path": "staging/urd/merged.tsv",
        "wikipron": True,
        "source": "WikiPron scrape of Wiktionary, via staging/urd/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
        # Until v0.7.0 these seventeen languages (the 639-2/3 half of the old
        # expanded tier) had no base bundle: they reached a release only
        # through build_expanded_v2.py, as their staging lexicon plus rows
        # distilled by the v2 models. They are built from the staging lexicon
        # alone now, like every other bundle.
    },
    # ---- The expanded tier (the Rust crate's `default_expanded()`) ----
    # Eleven tags that are not a base bundle's name. Until v0.6.1 each was
    # the staging lexicon plus rows distilled by the v2 models
    # (build_expanded_v2.py); since v0.7.0 it is the staging lexicon alone,
    # built like any other bundle. `tier` keeps them out of the base
    # manifest, where they would sit beside a bundle of the same language
    # (`deu` next to `de`) and answer for the same voices. Built on request:
    #   python3 build.py --langs deu,eng-US,... --out dist/expanded-build
    # then scripts/make_expanded_manifest.py writes expanded.json. The
    # crate opens `<tag>.fst` inside a bundle, so a tag cannot point at
    # another tag's bundle.
    "deu": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "de", "name": "German",
        "path": "staging/deu/merged.tsv",
        "source": "gruut-lang-de (PyPI) + WikiPron fills via staging",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "fas": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "fa", "name": "Persian",
        "path": "staging/fas/merged.tsv",
        "source": "gruut-lang-fa (PyPI) + WikiPron fills via staging",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "fra": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "fr", "name": "French",
        "path": "staging/fra/merged.tsv",
        "source": "gruut-lang-fr (PyPI) + WikiPron fills via staging",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "ita": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "it", "name": "Italian",
        "path": "staging/ita/merged.tsv",
        "source": "gruut-lang-it 2.0.1 (PyPI) + WikiPron fills via staging",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "nld": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "nl", "name": "Dutch",
        "path": "staging/nld/merged.tsv",
        "source": "gruut-lang-nl 2.0.2 (PyPI) + WikiPron fills via staging",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "por-BR": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "pt-BR", "name": "Portuguese (Brazil)",
        "path": "staging/por-BR/merged.tsv",
        "source": "WikiPron scrape of Wiktionary, Brazilian pronunciations, via staging/por-BR/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
    },
    "por-PT": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "pt-PT", "name": "Portuguese (Portugal)",
        "path": "staging/por-PT/merged.tsv",
        "source": "gruut-lang-pt (PyPI), the base `pt` bundle's lexicon, via staging/por-PT/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "spa-ES": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "es-ES", "name": "Spanish (Castilian)",
        "path": "staging/spa-ES/merged.tsv",
        "source": "gruut-lang-es (PyPI), the base `es` bundle's lexicon, via staging/spa-ES/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "spa-LatAm": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "es-419", "name": "Spanish (Latin America)",
        "path": "staging/spa-LatAm/merged.tsv",
        "source": "WikiPron scrape of Wiktionary, Latin American pronunciations, via staging/spa-LatAm/merged.tsv",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)",
    },
    "swe": {
        "kind": "staging", "tier": "expanded",
        "bcp47": "sv", "name": "Swedish",
        "path": "staging/swe/merged.tsv",
        "source": "gruut-lang-sv 2.0.1 (PyPI) + WikiPron fills via staging",
        "data_license": "CC-BY-SA-4.0 (Wiktionary-derived, confirmed by inspection 2026-11)",
        "license": "CC-BY-SA-4.0 (data: Wiktionary) + MIT (package)",
    },
    "eng-US": {
        # the base `en` bundle under its older tag, built from the same
        # rows, with the same pair tables and lookup-only backfill rows
        "kind": "staging", "tier": "expanded",
        "bcp47": "en-US", "name": "English (US)",
        "note": "the base `en` bundle under its older tag, from the same rows: Wiktionary's US-labelled IPA "
                "in one notation with gruut's en-US lexicon in front of it, rebuilt 2026-11-30 "
                "(docs/english-accents.md); the same pair tables and lookup-only backfill rows",
        "path": "staging/eng-US/merged.tsv",
        "kaikki": True,
        "extra_paths": ['staging/eng-US/backfill.tsv'],
        "p2p_pairs": ['staging/eng-US/p2p-espeak.tsv', 'staging/eng-US/p2p-misaki.tsv'],
        "source": 'kaikki:English (English Wiktionary extraction, US-labelled IPA) + gruut 2.0.0 en-us',
        "license": 'CC-BY-SA-4.0 (data: Wiktionary, kaikki and WikiPron) + MIT (gruut rows)',
    },
}

# NOTE: per-language Phonetisaurus WFSTs are a planned addition, to be
# TRAINED on these IPA lexicons so OOV output matches the bundle's
# alphabet. The published cmudict WFST emits ARPABET, which mismatches
# the IPA lexicons here (OOV words would produce unresolvable symbols),
# so no WFST ships in v1 bundles.


def pypi_sdist(pkg: str, pin: str | None = None) -> str:
    spec = f"{pkg}/{pin}" if pin else pkg
    with urllib.request.urlopen(f"https://pypi.org/pypi/{spec}/json") as r:
        info = json.load(r)
    for u in info["urls"]:
        if u["packagetype"] == "sdist":
            return u["url"]
    raise SystemExit(f"no sdist for {pkg}")


def download(url: str, dest: Path) -> None:
    print(f"  download {url}")
    with urllib.request.urlopen(url) as r, dest.open("wb") as f:
        shutil.copyfileobj(r, f)


def gruut_db_to_tsv(db_path: Path, tsv_path: Path) -> int:
    db = sqlite3.connect(str(db_path))
    rows = db.execute(
        "SELECT word, phonemes FROM word_phonemes WHERE pron_order = 0 "
        "ORDER BY word COLLATE NOCASE"
    )
    n = 0
    with tsv_path.open("w", encoding="utf-8") as f:
        for word, pron in rows:
            pron = " ".join(pron.split())
            if word and pron:
                f.write(f"{word}\t{pron}\n")
                n += 1
    return n


def cmudict_to_tsv(src: Path, tsv_path: Path) -> int:
    """Marker-only conversion: pass through, the fst-compile --format
    cmudict path handles ARPABET→IPA. We emit a `# format: cmudict`
    hint by relying on auto-detection. Lines may carry trailing `#`
    etymology annotations ("aalborg AO1 L B AO0 R G # place, danish") —
    strip them: ARPABET is A-Z + stress digits only, so `#` can never
    be a phone."""
    n = 0
    with tsv_path.open("w", encoding="utf-8") as out, src.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if line and not line.startswith(";"):
                if " #" in line:
                    line = line.split(" #", 1)[0].rstrip()
                if line:
                    out.write(line + "\n")
                    n += 1
    return n


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_lang(
    lang: str, work: Path, dist: Path, version: str, train: bool = True,
    train_iters: int | None = None,
) -> dict | None:
    meta = LANGUAGES.get(lang)
    extra = EXTRAS.get(lang) or {}
    print(f"== {lang}")
    with tempfile.TemporaryDirectory(dir=work) as td:
        td = Path(td)
        if meta:
            pkg = meta["pkg"]
            sdist = td / "s.tar.gz"
            download(pypi_sdist(pkg), sdist)
            subprocess.run(["tar", "xzf", str(sdist), "-C", str(td)], check=True)
            # gruut_lang_de-2.0.1/gruut_lang_de/lexicon.db
            dbs = list(td.rglob("lexicon.db"))
            dbs = [d for d in dbs if "espeak" not in str(d)]
            if not dbs:
                print(f"  !! no lexicon.db in {pkg}")
                return None
            n = gruut_db_to_tsv(dbs[0], td / "lex.tsv")
            source = f"PyPI:{pkg}"
            license_ = meta["license"]
        else:
            if not extra:
                print(f"  !! unknown language {lang}")
                return None
            if extra.get("kind") == "staging":
                staging_src = ROOT / extra["path"]
                if not staging_src.is_file():
                    print(f"  !! staging source missing: {staging_src}")
                    return None
                # extra_paths (e.g. distilled function words) concatenate
                # behind the primary source, first spelling wins. They stay
                # OUT of merged.tsv on purpose: merged.tsv is what the ByT5
                # training corpus is rebuilt from, and model-generated rows
                # must never feed their own trainer.
                seen_words: set[str] = set()
                n = 0
                with (td / "lex.tsv").open("w", encoding="utf-8") as out_f:
                    for src in (staging_src, *(ROOT / p
                                               for p in extra.get("extra_paths", ()))):
                        if not src.is_file():
                            print(f"  !! extra source missing: {src}")
                            return None
                        for line in src.read_text(encoding="utf-8").splitlines():
                            if not line.strip() or "\t" not in line:
                                continue
                            word = line.split("\t", 1)[0]
                            if word in seen_words:
                                continue
                            seen_words.add(word)
                            n += 1
                            out_f.write(line + "\n")
                source = extra.get("source", f"staging:{extra['path']}")
                license_ = extra.get(
                    "license",
                    "CC-BY-SA-4.0 (data: Wiktionary via WikiPron) + MIT (tooling)"
                    if extra.get("wikipron") else
                    "CC-BY-SA-4.0 (data: Wiktionary via kaikki) + MIT (tooling)"
                    if extra.get("kaikki") else None,
                )
            else:
                src = td / "cmudict.dict"
                download(extra["url"], src)
                n = cmudict_to_tsv(src, td / "lex.tsv")
                source = "github:cmusphinx/cmudict"
                license_ = extra["license"]

        # compile with floravox-fst-compile
        tsv = td / "lex.tsv"
        stem = td / lang
        r = subprocess.run(
            ["floravox-fst-compile", str(tsv), str(stem)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            print(f"  !! fst-compile failed: {r.stderr.strip()}")
            return None
        print(f"  entries: {n}")

        # sherpa-onnx 2.0 lexicon.txt format: `word\tp1 p2 p3`
        # (their Alternative 1 for the espeak-ng removal,
        # k2-fsa/sherpa-onnx#3731) — same data, consumable by every
        # sherpa-onnx binding with zero code.
        lexicon_txt = td / "lexicon.txt"
        if extra.get("kind") == "cmudict":
            # ARPABET rows must convert to spaced IPA (the crate's own
            # notation table, via examples/arpabet) — raw CMUdict lines
            # are space-separated ARPABET and unusable by sherpa readers.
            # -j2: compiling the full dep tree on a small CI runner
            # alongside the bundle build has OOMed (rustc exit 101).
            r = subprocess.run(
                ["cargo", "build", "--release", "--quiet", "--jobs", "2",
                 "--example", "arpabet"],
                cwd=ROOT, check=False, capture_output=True, text=True,
            )
            if r.returncode != 0:
                raise SystemExit(
                    "arpabet example failed to build:\n"
                    f"{r.stdout}\n{r.stderr}"
                )
            conv = ROOT / "target/release/examples/arpabet"
            with lexicon_txt.open("wb") as lf:
                with tsv.open("rb") as src:
                    subprocess.run([str(conv)], stdin=src, stdout=lf, check=True)
        else:
            shutil.copyfile(tsv, lexicon_txt)
        # every distinct token of the pronunciation column, for a consumer
        # that has to map this lexicon's phones onto another alphabet without
        # opening the bundle (voicegarden-lexicons#19): phones, and where a
        # language writes them as tokens of their own, stress marks and
        # tone digits
        phones: set[str] = set()
        with lexicon_txt.open(encoding="utf-8") as lf:
            for line in lf:
                phones.update(line.rstrip("\n").partition("\t")[2].split())
        bundle_files = [
            stem.with_suffix(".fst"),
            stem.with_suffix(".pho"),
            lexicon_txt,
        ]

        # Per-language Phonetisaurus model trained on this lexicon, so
        # OOV output uses the bundle's own alphabet by construction.
        # Some locales opt out (EXTRAS "no_train") where char-level
        # alignment makes the WFST large and weak — Han-script zh keeps
        # a 7 MB dictionary bundle; OOV words fall back char-wise to
        # the dictionary itself (every Han char carries an entry).
        phonetisaurus_meta = None
        if train and not extra.get("no_train") \
            and shutil.which("floravox-train-phonetisaurus"):
            model_out = td / "phonetisaurus.fst"
            metrics_out = td / "metrics.json"
            # cmudict trains on the CONVERTED IPA rows, not the raw
            # ARPABET (training on ARPABET panics: empty grapheme table)
            train_src = lexicon_txt if extra.get("kind") == "cmudict" else tsv
            cmd = ["floravox-train-phonetisaurus", str(train_src), str(model_out),
                   "--metrics", str(metrics_out)]
            # per-locale overrides (e.g. Han scripts need lower n-gram
            # order: order-7 WFSTs hit 65% coverage at 82 MB, order-3
            # reaches 88% at 13 MB)
            for flag, key in (("--order", "order"), ("--iters", "iters"),
                              ("--gmax", "gmax"), ("--pmax", "pmax")):
                if key in extra.get("train_params", {}):
                    cmd += [flag, str(extra["train_params"][key])]
            if train_iters:
                cmd += ["--iters", str(train_iters)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                print(f"  !! training failed: {r.stderr.strip()[-500:]}")
                return None
            bundle_files.append(model_out)
            phonetisaurus_meta = json.loads(metrics_out.read_text())
            print(f"  phonetisaurus: exact {phonetisaurus_meta['exact_match']:.1%}, "
                  f"PER {phonetisaurus_meta['per']:.1%}")
        elif train and not extra.get("no_train"):
            print("  !! floravox-train-phonetisaurus not on PATH; skipping WFST")
        ph_license = None

        # package tar.gz
        tar_path = dist / f"{lang}.tar.gz"
        pairs = []
        with tarfile.open(tar_path, "w:gz") as tar:
            for f in bundle_files:
                tar.add(f, arcname=f.name)
            for rel in extra.get("p2p_pairs", ()):
                pf = ROOT / rel
                if pf.exists():
                    tar.add(pf, arcname=pf.name)
                    pairs.append(pf.name)
            notice = f"voicegarden-lexicons {lang}\nsource: {source}\nlicense: {license_}\n"
            dl = (meta or EXTRAS[lang]).get("data_license", "")
            if extra.get("kaikki"):
                notice += (
                    "data provenance: kaikki.org extraction of the English\n"
                    "  Wiktionary, CC BY-SA 4.0, (c) Wiktionary contributors.\n"
                    "  https://creativecommons.org/licenses/by-sa/4.0/\n"
                    "  Adaptations must carry the same license + attribution.\n"
                )
                if extra.get("small"):
                    notice += f"note: {extra['small']}\n"
                if extra.get("note"):
                    notice += f"note: {extra['note']}\n"
            elif extra.get("wikipron"):
                notice += (
                    "data provenance: WikiPron scrape of Wiktionary\n"
                    "  (https://github.com/CUNY-CL/wikipron), CC BY-SA 4.0,\n"
                    "  (c) Wiktionary contributors.\n"
                    "  https://creativecommons.org/licenses/by-sa/4.0/\n"
                    "  Adaptations must carry the same license + attribution.\n"
                )
                if extra.get("small"):
                    notice += f"note: {extra['small']}\n"
                if extra.get("note"):
                    notice += f"note: {extra['note']}\n"
            elif "CC-BY-SA" in dl:
                notice += (
                    "data provenance: Wiktionary (via Kyubyong/pron_dictionaries\n"
                    "  -> gruut-lang); CC BY-SA 4.0, (c) Wiktionary contributors.\n"
                    "  https://creativecommons.org/licenses/by-sa/4.0/\n"
                    "  Adaptations must carry the same license + attribution.\n"
                )
                if "confirmed by inspection" in dl:
                    notice += (
                        "  (gruut-lang pack has no upstream statement; Wiktionary\n"
                        "  extraction confirmed by inspection 2026-11 — see\n"
                        "  docs/sherpa-coverage.md)\n"
                    )
                elif "inferred" in dl:
                    notice += (
                        "  (provenance inferred -- gruut-lang pack not in the\n"
                        "  pron_dictionaries prebuilt list; per-language\n"
                        "  confirmation pending, see issue #1)\n"
                    )
                if extra.get("small"):
                    notice += f"note: {extra['small']}\n"
                if extra.get("note"):
                    notice += f"note: {extra['note']}\n"
            for line in extra.get("more_sources", ()):
                notice += line + "\n"
            if ph_license:
                notice += f"phonetisaurus.fst: {PHONETISAURUS_EN['url']} ({ph_license})\n"
            if pairs:
                notice += PAIRS_NOTICE
            info = tarfile.TarInfo("NOTICE")
            info.size = len(notice.encode())
            tar.addfile(info, io.BytesIO(notice.encode()))

        return {
            "lang": lang,
            "name": (meta or EXTRAS[lang])["name"],
            "bcp47": (meta or EXTRAS[lang])["bcp47"],
            "entries": n,
            "license": license_,
            "source": source,
            "phonetisaurus": phonetisaurus_meta,
            "file": f"{lang}.tar.gz",
            "sha256": sha256(tar_path),
            "size_bytes": tar_path.stat().st_size,
            "format": "floravox-fst-lexicon/1",
            "floravox_tag": FLORAVOX_TAG,
            "version": version,
            "phones": sorted(phones),
            # the build's per-language note, the text the NOTICE carries as its
            # note: line: how this lexicon's notation is written and where it
            # came from (null where the build records none)
            "conventions": extra.get("note"),
            # the convention pair tables shipped beside lexicon.txt, if any
            **({"p2p_pairs": pairs} if pairs else {}),
        }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", help="comma-separated subset")
    ap.add_argument("--out", default="dist")
    ap.add_argument("--version", default="dev")
    ap.add_argument("--no-train", action="store_true",
                    help="skip Phonetisaurus training (fast CI mode)")
    ap.add_argument("--train-iters", type=int, default=None,
                    help="override EM iterations (quick smoke runs)")
    args = ap.parse_args()

    dist = Path(args.out)
    dist.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="vgl-build-"))

    # dedupe: gruut locales moved to EXTRAS keep a None placeholder in
    # LANGUAGES for documentation — without deduping they'd build twice
    # and emit duplicated manifest entries (gzip timestamps make the
    # second build's sha differ from the first)
    langs = args.langs.split(",") if args.langs else [
        l for l in dict.fromkeys(list(LANGUAGES) + list(EXTRAS))
        if (EXTRAS.get(l) or {}).get("tier") != "expanded"]

    # subset builds merge into the existing manifest instead of clobbering
    prior_path = dist / "lexicons.json"
    prior: dict[str, dict] = {}
    if args.langs and prior_path.exists():
        try:
            for e in json.loads(prior_path.read_text())["languages"]:
                prior[e["lang"]] = e
        except (json.JSONDecodeError, KeyError):
            pass

    entries = []
    failed: list[str] = []
    for lang in langs:
        entry = build_lang(
            lang.strip(), work, dist, args.version,
            train=not args.no_train, train_iters=args.train_iters,
        )
        if entry:
            entries.append(entry)
            prior[entry["lang"]] = entry
        else:
            failed.append(lang.strip())
    if failed:
        # a full build must never silently shrink the manifest (that is
        # how v0.4.0 lost en-cmudict for two releases)
        print(f"\n!! {len(failed)} bundle(s) FAILED to build: {', '.join(failed)}")
        if not args.langs:
            print("!! full build — refusing to write a manifest that "
                  "silently drops published bundles")
            for lang in failed:
                print(f"!! missing from this build: {lang}")
            return 1
        # subset builds continue (incremental workflow), but CI and
        # humans get a hard-to-miss warning
        print("::warning::subset build dropped bundles: " + ", ".join(failed))

    languages = list(prior.values()) if args.langs else entries
    manifest = {
        "version": args.version,
        "format": "voicegarden-lexicons/1",
        "generator": f"floravox-fst-compile {FLORAVOX_TAG}",
        "languages": sorted(languages, key=lambda e: e["lang"]),
    }
    (dist / "lexicons.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"\nwrote {dist / 'lexicons.json'} ({len(entries)} languages)")
    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
