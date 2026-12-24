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

`lexicons.json` lists every bundle with its file name, SHA-256, size, entry count, licence and source, and the holdout exact match of its guesser. The largest:

{LARGEST_TABLE}

`expanded.json` serves the Rust crate's expanded archive, which fetches {N_EXPANDED} languages by their older tags (`deu`, `fra`, `swe`, `eng-US`, ...): {N_SHARED} of them are the same bundle as in `lexicons.json`, and the other {N_OWN} ({OWN_SAMPLE}) are bundles of their own under that tag, built from the same dictionaries as before.

## How to use it

- **Rust**: `cargo add voicegarden-lexicons`; `LexiconArchive::default_archive()` reads `lexicons.json` and fetches a bundle by BCP-47 tag, once, then caches it. `default_expanded()` reads `expanded.json`.
- **Any language with an FFI**: [floravox](https://github.com/AACTools/floravox) builds a small C API over the same bundles.
- **sherpa-onnx 2.x**: point the lexicon setting of a piper-family voice at the bundle's `lexicon.txt`. For English voices left without a phonemizer, the American bundle also carries two convention pair tables (`p2p-espeak.tsv`, `p2p-misaki.tsv`) that turn its pronunciations into the voice's own.
- **Plain files**: download a bundle and read `lexicon.txt`.
- **Neural models**: the [ByT5 spelling → pronunciation](https://huggingface.co/willwade/byt5-g2p-multilingual) and [pronunciation → spelling](https://huggingface.co/willwade/byt5-p2g-multilingual) models (small and tiny) were trained on these lexicons and fill in what they lack, at run time. For words a bundle lacks, the models are far better than the bundled guesser.

## What changed in {VERSION}

- **English is rebuilt by accent, each in one notation.** `en` is General American ({EN_ENTRIES} entries), `en-GB` British ({ENGB_ENTRIES}); `en-AU`, `en-NZ`, `en-CA`, `en-Scotland`, `en-IN`, `en-IE`, `en-SG`, `en-ZA` join them. The stress mark is written as its own token before the stressed vowel, primary stress only, diphthongs as two tokens. The old lexicons were in a mixed state: a quarter of the American rows were corrupt, more than half of both rested on pronunciations Wiktionary never labelled for an accent, and the British lexicon carried 93,155 American rows under a British name. Code that assumed the old notation, a token inventory for instance, needs updating; the convention pair tables for sherpa-onnx's espeak voices are in the `en` bundle, made again for the new notation.
- **{ADDED_BUNDLES} bundles added** to `lexicons.json`, most of them Wiktionary's living languages of at least 5,000 entries harvested through kaikki.org; {N_SHARED} languages that previously had only an "expanded" bundle now have a plain one built from Wiktionary alone, with a trained guesser.
- **Mandarin and Cantonese grew** with readings from Unihan and CC-CEDICT.
- **Behind the two great English lexicons, for lookup only**, come rows for words the lexicon lacks: {BACKFILL_US} American and {BACKFILL_UK} British, each the other accent's attested pronunciation converted by rule and kept only where espeak-ng's voice agreed with the conversion (measured right in about 90% of attested words). They are never used to train the models.
- **{BACKFILL_GU} Gujarati rows, for lookup only**: the numbers 0-99 as CLDR spells them, and the words of running text Wiktionary has no entry for, read alike by two rule-based readers (measured right in about 90% of the attested words on which they agree). They too are never used to train the models.
- **No distilled rows.** Earlier releases' "expanded" bundles added pronunciations distilled by neural models of August. Those rows are gone: the models they came from score far below the current ones, and every row in this version comes from a dictionary.

## Licences

Each bundle carries its data source's licence, recorded in `lexicons.json` and in the NOTICE inside the bundle: Wiktionary-derived data is **CC BY-SA 4.0** (attribution to Wiktionary contributors; adaptations carry the same licence), gruut's and the tooling's MIT, CMUDict BSD. No GPL data is included.

## Not here

- espeak-ng's data (GPL), never used as a source.
- Rows a model guessed. What the models can do, they do at run time.

## Related

[voicegarden-lexicons](https://github.com/AACTools/voicegarden-lexicons) (the build, the audits and the docs) · [floravox-training](https://github.com/willwade/floravox-training) (how the models were trained and compared) · the models: [g2p small](https://huggingface.co/willwade/byt5-g2p-multilingual), [p2g small](https://huggingface.co/willwade/byt5-p2g-multilingual), [g2p tiny](https://huggingface.co/willwade/byt5-g2p-multilingual-tiny), [p2g tiny](https://huggingface.co/willwade/byt5-p2g-multilingual-tiny).
