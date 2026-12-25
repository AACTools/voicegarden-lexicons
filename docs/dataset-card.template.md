---
license: cc-by-sa-4.0
pretty_name: Floravox pronunciation lexicons
language_creators:
  - crowdsourced
  - expert-generated
multilinguality: multilingual
task_categories:
  - text-to-speech
tags:
  - speech
  - tts
  - phonemization
  - lexicon
  - ipa
  - g2p
  - p2g
  - multilingual
  - pronunciation
size_categories:
  - 1M<n<10M
# bundles and manifests, not a table: left on, the Hub's viewer tries to
# read the JSON as rows and shows an error panel
viewer: false
source_datasets:
  - original
---

# Floravox pronunciation lexicons

Pronunciation dictionaries for text to speech, in {N_BUNDLES} bundles for {N_BUNDLES} languages and varieties, {ENTRIES} entries in all. To speak a word, a speech engine needs to know how it is pronounced; the usual way is a lookup from the word to its sounds written as phonemes. These are those lookups, built from open sources: Wiktionary (through kaikki.org and WikiPron), gruut, CMUDict and a few hand-checked additions. Version **{VERSION}** of [voicegarden-lexicons](https://github.com/AACTools/voicegarden-lexicons), the same files as its [GitHub release]({RELEASE_URL}), with the same hashes.

## What is in a bundle

Each bundle is a `<lang>.tar.gz` with:

| File | What it is |
|---|---|
| `<lang>.fst` + `<lang>.pho` | the dictionary in floravox's fast-lookup format |
| `phonetisaurus.fst` | a model that guesses pronunciations for words the dictionary lacks, trained on that dictionary |
| `lexicon.txt` | the same dictionary as plain text (`word<TAB>phonemes`), in the format sherpa-onnx reads |
| `NOTICE` | where the data came from and its licence |

`lexicons.json` lists every bundle with its file name, SHA-256, size, entry count, licence and source, the holdout exact match of its guesser, and the distinct tokens of its lexicon (`phones`) with the build's note on its notation (`conventions`). The largest:

{LARGEST_TABLE}

`expanded.json` serves the Rust crate's expanded archive, which fetches {N_EXPANDED} languages by their older tags (`deu`, `fra`, `swe`, `eng-US`, ...): {N_SHARED} of them are the same bundle as in `lexicons.json`, and the other {N_OWN} ({OWN_SAMPLE}) are bundles of their own under that tag, built from the same dictionaries as before.

## How to use it

- **Rust**: `cargo add voicegarden-lexicons`; `LexiconArchive::default_archive()` reads `lexicons.json` and fetches a bundle by BCP-47 tag, once, then caches it. `default_expanded()` reads `expanded.json`.
- **Any language with an FFI**: [floravox](https://github.com/AACTools/floravox) builds a small C API over the same bundles.
- **sherpa-onnx 2.x**: point the lexicon setting of a piper-family voice at the bundle's `lexicon.txt`. For English voices left without a phonemizer, the American bundle also carries two convention pair tables (`p2p-espeak.tsv`, `p2p-misaki.tsv`) that turn its pronunciations into the voice's own.
- **Plain files**: download a bundle and read `lexicon.txt`.
- **Neural models**: the [ByT5 spelling → pronunciation](https://huggingface.co/willwade/byt5-g2p-multilingual) and [pronunciation → spelling](https://huggingface.co/willwade/byt5-p2g-multilingual) models (small and tiny) were trained on these lexicons and fill in what they lack, at run time. For words a bundle lacks, the models are far better than the bundled guesser.

## What changed in {VERSION}

- **Estonian gained 32,799 rows from forced alignment.** They are the words heard at least twice in Common Voice Scripted Speech 28.0. A model trained on the dictionary itself wrote their pronunciations and the audio only timed them, so the dictionary goes from 2,747 to 35,546 entries. The rows are machine-generated, and the bundle's NOTICE says so.
- **German, Persian and French carry the Wiktionary rows they lacked.** Until now they were the gruut packages alone: `de` 277,912 -> 306,939 entries, `fa` 47,143 -> 54,964, `fr` 90,114 -> 148,851.
- **{BACKFILL_GU} Gujarati rows, for lookup only**, behind a dictionary that also gained 116 words: the numbers 0-99 as CLDR spells them, and the words of running text Wiktionary has no entry for, read alike by two rule-based readers (measured right in about 90% of the attested words on which they agree). They are never used to train the models.
- **Keys with a space in them are gone** from twelve dictionaries, 29,940 rows in all. No lookup of one token at a time reaches such a key, so those rows only inflated the counts. `vi` goes from 28,662 to 6,627 entries; the next largest changes are `ka` (24,647 to 22,010) and `ku` (2,507 to 2,291), and the other nine dictionaries lost about 3% or fewer.
- **{ADDED_BUNDLES} bundles added**: the set of languages and tags is the same as in v0.7.0.
- **English is still built by accent**, each in one notation: `en` General American ({EN_ENTRIES} entries), `en-GB` British ({ENGB_ENTRIES}), with {BACKFILL_US} American and {BACKFILL_UK} British rows behind them for lookup only, the other accent's attested pronunciation converted by rule and kept where espeak-ng's voice agreed.
- **No distilled rows**, as in v0.7.0: every row comes from a dictionary, a forced alignment or a rule-based reader.

## Licences

Each bundle carries its data source's licence, recorded in `lexicons.json` and in the NOTICE inside the bundle: Wiktionary-derived data is **CC BY-SA 4.0** (attribution to Wiktionary contributors; adaptations carry the same licence), gruut's and the tooling's MIT, CMUDict BSD. No GPL data is included.

## Not here

- espeak-ng's data (GPL), never used as a source.
- Rows a model guessed. What the models can do, they do at run time.

## Related

[voicegarden-lexicons](https://github.com/AACTools/voicegarden-lexicons) (the build, the audits and the docs) · [floravox-training](https://github.com/willwade/floravox-training) (how the models were trained and compared) · the models: [g2p small](https://huggingface.co/willwade/byt5-g2p-multilingual), [p2g small](https://huggingface.co/willwade/byt5-p2g-multilingual), [g2p tiny](https://huggingface.co/willwade/byt5-g2p-multilingual-tiny), [p2g tiny](https://huggingface.co/willwade/byt5-p2g-multilingual-tiny).
