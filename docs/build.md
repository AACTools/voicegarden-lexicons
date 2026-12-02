# Building a bundle, end to end

The build (`build.py`) is deterministic given its sources:

1. Download the source lexicon:
   - gruut languages: the `gruut-lang-<xx>` sdist from PyPI (MIT);
     `lexicon.db` is SQLite (`word_phonemes(word, phonemes, pron_order,
     role)`).
   - `en`: no download any more. It is built from `staging/eng-US/merged.tsv`,
     gruut's en-US lexicon with Wiktionary's US-labelled IPA behind it
     (`scripts/build_english_accents.py`, docs/english-accents.md), like
     `en-GB` and the other English accents from `staging/eng-*/merged.tsv`.
   - `en-cmudict`: cmusphinx/cmudict master (BSD-2-style).
2. Convert to floravox TSV: default pronunciation per word
   (`pron_order = 0`), whitespace-normalized phoneme strings.
3. Compile with `floravox-fst-compile` (from the floravox tag recorded in
   `floravox_tag`): `lang.fst` + `lang.pho`.
4. Package `lang.tar.gz` containing the lexicon pair, an optional
   `phonetisaurus.fst` (English bundles carry the BSD-3 cmudict WFST from
   AdolfVonKlein/phonetisaurus-downloads), and a NOTICE with source and
   license provenance.
5. Emit the manifest entry: SHA-256, size, entry count, licenses.

Consumers should verify SHA-256 against `lexicons.json` (the fetcher
crate does this by default).

## Where each lexicon comes from

`staging/<lang>/merged.tsv` is what bundles and the training corpus are
built from. For most languages `merge_sources.py` makes it from the
sources beside it. For some it is then rewritten in place by a fold
script, four are staged from gruut by `stage_gruut_only.py`, and twelve
were brought back from a rented box as finished files; most of those now
have their sources again. `scripts/audit_lexicon_recipes.py` records the
recipe of every lexicon and verifies it by running it in a scratch copy
(`audit/lexicon-recipes.json`): 263 of 265 reproduce byte for byte, and
the two that do not are listed with the reason. Run it when a source or
a fold changes. A fold that changes a source has to be followed by the
merge, or the bundle and the corpus drift apart, as they did for
Vietnamese (docs/chinese-readings.md). Harvested languages are
registered by `scripts/register_onboarded.py`, which leaves any language
already in `build.py` alone.

## Adding a language

Add an entry to `LANGUAGES`/`EXTRAS` in `build.py` and open a PR; CI
builds and validates it. Requirements: a permissively-licensed word→IPA
source whose symbols are compatible with espeak-style voice inventories
(floravox's symbol resolver handles length marks, tie bars, ASCII
homoglyphs, and unsupported diacritics).

## Relationship to sherpa-onnx-tts-models

`lexicons.json` keys on `bcp47`, the same join key that registry exposes
per model (`model.language[].lang_code`), so voice→lexicon routing is a
manifest join today. The planned end state merges both registries into
one published list; until then they stay sibling repos.

## Cutting a release

`build.py` builds the base tier. A release has a second tier, written by
`scripts/make_expanded_manifest.py`, and is built and gated locally: the
whole procedure, and why CI has no job on a tag, is in
[releasing.md](releasing.md).
