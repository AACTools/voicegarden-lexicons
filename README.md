# voicegarden-lexicons

Pronunciation dictionaries for text to speech, one bundle per language. Part of the [VoiceGarden](https://github.com/AACTools) group.

## What this is

A speech engine has to know how a word sounds before it can say it. Most projects get that from [espeak-ng](https://github.com/espeak-ng/espeak-ng), which writes pronunciations with rules. espeak-ng is GPL, so it cannot ship inside Apache-2.0 or MIT code, and sherpa-onnx is removing it for that reason ([k2-fsa/sherpa-onnx#3731](https://github.com/k2-fsa/sherpa-onnx/issues/3731)).

This archive is a replacement you can ship. For each language it publishes a dictionary: words on one side, their sounds written as phonemes on the other. A small Rust crate downloads the language you ask for and caches it. Every dictionary also comes as a plain text file that sherpa-onnx and anything else can read.

The data comes almost entirely from Wiktionary, so it is licensed CC BY-SA 4.0: credit Wiktionary's contributors and share adaptations alike. The build code is Apache-2.0 or MIT. No GPL data is included. Each bundle's NOTICE says exactly which licence applies to it.

## What is in a bundle

Each bundle is a `<lang>.tar.gz` with:

| File | What it is |
|---|---|
| `<lang>.fst` and `<lang>.pho` | the dictionary: each word with its sounds, in a fast lookup format |
| `phonetisaurus.fst` | a small model that guesses the sounds of a word the dictionary does not have, in the same notation |
| `lexicon.txt` | the dictionary as plain text (`word<TAB>phonemes`), in the format sherpa-onnx reads, so Python, C, C++ and Node programs can use it directly |
| `NOTICE` | where the data came from and its licence |

`lexicons.json` lists every bundle with its download URL, SHA-256, size, entry count and licence.

## Coverage

Two numbers matter: how many words a bundle holds, and how much running text those words cover. The second is the one that decides what a voice can say on a given sentence.

### How large

The current build has 167 bundles with 4,322,580 words in all. Half of the bundles hold fewer than 1,300 words; eleven hold 100,000 or more. The thirty largest:

| Bundle | Entries | Bundle | Entries |
|---|---|---|---|
| es | 595,857 | hu | 67,835 |
| ru | 545,315 | pt | 64,757 |
| de | 306,939 | mk | 63,424 |
| zh | 274,813 | ja | 59,525 |
| yue | 239,706 | uk | 55,209 |
| fin | 174,010 | fa | 54,964 |
| en | 167,058 | bg | 49,115 |
| fr | 148,851 | cs | 43,987 |
| pol | 146,081 | lv | 42,882 |
| en-cmudict | 135,166 | et | 35,546 |
| en-GB | 122,738 | ko | 35,159 |
| it | 91,133 | hin | 30,379 |
| sw | 81,219 | vi | 28,662 |
| la | 72,783 | hr | 26,346 |
| nl | 70,493 | lt | 25,748 |

### How much running text a dictionary answers

A dictionary helps only for the words it contains. `scripts/scope_vocabulary.py` measures how often that is: it takes random articles from each language's Wikipedia, lists the words, and counts the share the bundle's dictionary answers. What it cannot answer goes to the bundle's guesser, which is right some of the time. That rate is the bundle's `phonetisaurus.exact_match` in `lexicons.json`.

| Bundle | Dictionary answers | Guesser right on held-out words |
|---|---|---|
| de | 79.8% | 86.2% |
| lv | 71.5% | 83.3% |
| ga | 65.5% | 35.4% |
| tn | 65.4% | 92.9% |
| et | 63.8% | 92.0% |
| hu | 59.6% | 96.0% |
| af | 50.4% | 75.4% |
| ka | 43.4% | 99.0% |
| no | 42.3% | 76.1% |
| lb | 40.3% | 50.5% |
| ne | 34.4% | 71.0% |
| sq | 24.8% | 75.7% |
| kk | 13.9% | 30.6% |
| ku | 11.3% | 91.1% |

These are the languages that have been measured ([audit/vocabulary-scoping.json](audit/vocabulary-scoping.json)), not all 167. The large languages with long Wiktionaries (English, Spanish, Russian) have not been measured this way, and no figure is claimed for them.

Across all bundles the guesser's rate runs from 0% to 99.9%, with a median of about 56%. The small dictionaries are the plain case: the bundle holds what Wiktionary had, and the guesser fills the rest.

Gujarati is the one bundle with lookup rows and a measurement. Its dictionary answers 24.5% of Gujarati Wikipedia words; with its 3,357 lookup rows that becomes 62.8%.

## Where the data comes from

| Source | Licence | Bundles |
|---|---|---|
| [kaikki.org](https://kaikki.org/), a full extraction of the English Wiktionary | CC BY-SA 4.0 | 118 |
| [WikiPron](https://github.com/CUNY-CL/wikipron), a filtered scrape of the same | CC BY-SA 4.0 | 35 |
| [gruut](https://pypi.org/project/gruut/) packages | MIT code; their data is Wiktionary's, CC BY-SA 4.0 | 12 |
| [CMUDict](https://github.com/cmusphinx/cmudict) | BSD-style | 1 (`en-cmudict`) |
| [VoxCommunis](https://github.com/pacscilab/VoxCommunis) alignments of Common Voice | CC0-1.0 | 1 (`tn`) |

gruut is the phonemizer piper's non-English voices were trained with, so its symbol choices match what those voices expect. As a check, we sampled 236,000 symbols from the German lexicon against piper's `de_DE-thorsten` voice: none failed to resolve.

Some bundles also carry rows that a program wrote, not a dictionary:

- **`lv`** has 41k rows from our own forced alignment of Common Voice. The audio only timed the words; a model trained on the dictionary wrote the pronunciations.
- **`tn`** has rows from VoxCommunis' alignment of Common Voice, read the same way.
- **`en`, `en-GB` and `gu`** have lookup rows behind them, for words their dictionaries lack. For English it is the other accent's pronunciation converted by rule; for Gujarati it is the number words and the commonest words of running text.

Each bundle's NOTICE says which rows these are and what they are licensed as. Rows made from a Common Voice download are labelled machine-generated there, as the terms of that download ask ([docs/data-sources.md](docs/data-sources.md)).

Two things to know about the rest. Folds bring a few languages' notation into line with the voice that will speak them: Georgian, Korean, Serbian and Croatian pitch accents, Vietnamese tones, the Mandarin tone digits. And `zh` and `yue` ship as dictionaries only: a guesser trained on Han characters is huge and weak, so an unknown word falls back to its characters, which all have entries. [docs/sherpa-coverage.md](docs/sherpa-coverage.md) maps every piper voice to a bundle, or says why it needs none.

## The expanded tier

The crate has a second archive, `LexiconArchive::default_expanded()`, which reads `expanded.json` from the latest release. It answers 28 tags that users fetch by, such as `deu`, `eng-US`, `spa-ES` and `por-BR`.

Before v0.7.0 many of those bundles carried rows that neural models had guessed for common words. No such rows ship any more. The measured accuracy of the old ones, and why they were dropped, are in [docs/distill-audit.md](docs/distill-audit.md).

What the 28 tags are since v0.7.0:

- **17 are base bundles of the same name** (`ara`, `fin`, `pol`, `tur`, …), built from Wiktionary alone.
- **9 are base bundles under an older name**: `deu`, `fas` and `fra` (German, Persian and French from the staging lexicons that base `de`, `fa` and `fr` now build from too), `ita`, `nld`, `swe`, `por-PT`, `spa-ES` and `eng-US`.
- **2 are regional varieties the base tier has no bundle for**: `por-BR` and `spa-LatAm`.

Whether to rebuild the tier with the current models or retire it is [#14](https://github.com/AACTools/voicegarden-lexicons/issues/14).

Releases are built and cut locally, both tiers, and pass `make check-release` before their tag is pushed: [docs/releasing.md](docs/releasing.md). The same files are on the Hub as the dataset [willwade/floravox-lexicons](https://huggingface.co/datasets/willwade/floravox-lexicons).

## Recent changes

- **Base `de`, `fa` and `fr` now carry the Wiktionary rows they lacked.** They used to be the gruut packages alone. `de` goes from 277,912 to 306,939 words, `fa` from 47,143 to 54,964, `fr` from 90,114 to 148,851.
- **English was rebuilt by accent** on 2026-11-30. `en` is General American and `en-GB` British only; eight more accents follow. [docs/english-accents.md](docs/english-accents.md)
- **`zh` and `yue` grew** with readings from Unihan and CC-CEDICT. [docs/chinese-readings.md](docs/chinese-readings.md)
- **`gu` gained a 116-word kaikki fill**, and 3,357 lookup rows behind its dictionary.
- **`et` gained a 32,799-word alignment fill** from Common Voice, made the way `lv`'s was but by a script now (`scripts/align_cv_locale.sh`). Its dictionary goes from 2,747 to 35,546 words and answers 63.8% of Estonian Wikipedia words instead of 18.4%.
- **v0.7.0** gave plain bundles to seventeen languages that had only an expanded one.

101 Wiktionary-sourced bundles (CC BY-SA 4.0) were added on 2026-11-29 and 2026-11-30 by `scripts/onboard_batch.py`, in three harvests: the living languages' dictionaries of at least 5,000 entries, then of at least 500, then the historical, extinct and constructed ones: la 72,783, mk 63,424, ja 59,525, bg 49,115, be 10,140, rsk 8,218, az 6,121, ady 5,107, aii 5,095, syc 2,542, ba 2,495, egl 2,433, nci 2,330, lo 2,317, taa 2,137, or 2,026, mch 1,965, rif 1,788, gho 1,612, mak 1,587, mnc 1,562, ks 1,343, uby 1,332, tft 1,264, kw 1,214; and 76 more with 500 to 1,214 words each. They are in Wiktionary's own notation with stress kept, and are not in the ByT5 models until the next corpus rebuild and retrain. docs/coverage-ledger.md has every one with its score and what each harvest found.

## Quality and speed

The engine people compare against is espeak-ng, the GPL rules engine. We measured it on the same machine against the floravox tier chain:

| tier | cold start | per word | resident memory |
|---|---|---|---|
| espeak-ng rules | 10-65 ms | 9 ms | ~5 MB |
| our expanded dictionary (memory-mapped) | <5 ms | <0.1 ms | ~0 |
| our Phonetisaurus guesser | ~650 ms* | ~1 ms | ~70 MB |
| ByT5 tiny neural model (int8 ONNX) | 410 ms | 64 ms | ~122 MB |
| ByT5 small neural model (new harmonized) | 2.1 s | 150 ms | 1.2 GB |

*The harmonized models (v2, Aug 2026) are trained on 4.12M pairs with M2M-aligned IPA conventions. [G2P small](https://huggingface.co/willwade/byt5-g2p-multilingual) / [G2P tiny](https://huggingface.co/willwade/byt5-g2p-multilingual-tiny) / [P2G small](https://huggingface.co/willwade/byt5-p2g-multilingual) / [P2G tiny](https://huggingface.co/willwade/byt5-p2g-multilingual-tiny). The int8 ONNX variants are from the original v1 models; pending quantisation of v2.*

*unstripped debug binary, worst case. A warm process pays none of that.

Where espeak-ng still wins: a stream of unknown words. It pronounces any input in about 9 ms with no lookup, and it covers ~135 languages.

Where this archive wins: the words people actually write are often in the dictionary, and a lookup takes under a tenth of a millisecond. Two differences hold whatever the numbers. The licences let Apache-2.0 and MIT projects ship the data; espeak-ng's do not. And the phoneme symbols match what piper voices expect, which espeak's output does not. The reverse direction, phonemes to spelling, is covered here too; espeak does not do it.

The symbols were checked against the voices. Every bundled locale that serves a real voice has been audited against at least one real voice's set of phonemes, and the words that carry a symbol the voice lacks are listed per voice in [docs/sherpa-coverage.md](docs/sherpa-coverage.md).

What we have not done: a fair accuracy comparison against espeak on the same test words. Its transcriptions use a different symbol system, so scoring it against our dictionaries measures symbol mismatch as much as quality. Doing that properly needs a per-language mapping table. Until then we claim the licences, the matching symbols and the measured dictionary quality.

## Three ways to use it

1. From Rust:

```console
cargo add voicegarden-lexicons
```

```rust
use voicegarden_lexicons::LexiconArchive;

let archive = LexiconArchive::default_archive()?;   // reads the manifest
let bundle = archive.fetch("de")?;                  // downloads once, then caches
let mut g2p = bundle.phonemizer()?;                 // dictionary + spelling fallback
```

Expanded bundles work the same way through `LexiconArchive::default_expanded()`. Bundles are cached under `~/.voicegarden/lexicons`. Set `VOICEGARDEN_LEXICON_DIR` to move the cache or `VOICEGARDEN_LEXICON_URL` to use a mirror.

2. From any language with an FFI: [floravox](https://github.com/AACTools/floravox) builds `libfloravox_capi.so` with a small C API (`vg_phonemizer_open_lang`, `vg_phonemize_token`, free). Python via ctypes:

```python
import ctypes
lib = ctypes.CDLL("libfloravox_capi.so")
lib.vg_phonemizer_open_lang.restype = ctypes.c_void_p
lib.vg_phonemize_token.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                   ctypes.c_char_p, ctypes.c_int]
p = lib.vg_phonemizer_open_lang(b"de")
buf = ctypes.create_string_buffer(512)
lib.vg_phonemize_token(p, b"guten", buf, len(buf))
print(buf.value.decode())     # g uː t ə n
```

3. As plain files: download a bundle from [releases](https://github.com/AACTools/voicegarden-lexicons/releases), or from the [floravox-lexicons dataset on the Hub](https://huggingface.co/datasets/willwade/floravox-lexicons) (the same files). The American bundle also carries two convention pair tables for sherpa-onnx 2.x voices left without a phonemizer (`p2p-espeak.tsv`, `p2p-misaki.tsv`; docs/english-accents.md). If you use sherpa-onnx, point its lexicon setting at `lexicon.txt` inside.

## Language codes

Bundles are keyed on BCP-47 codes (`de`, `en-US`, ...). The fetcher accepts exact matches and language-prefix matches, so a voice labelled `de-DE` or `pt-BR` resolves to the nearest bundle.

## Building locally

```console
make all          # download sources, build every bundle + manifest
make build-lang LANG=de
cargo test        # library tests, offline
```

You need python3, curl, and `cargo install --locked floravox-g2p --bin floravox-fst-compile` from crates.io. `docs/build.md` describes the pipeline step by step.

## Docs

| Doc | What it covers |
|---|---|
| [docs/build.md](docs/build.md) | the build pipeline, end to end |
| [docs/sherpa-coverage.md](docs/sherpa-coverage.md) | which piper voice each bundle serves, and the phoneme audit |
| [docs/data-sources.md](docs/data-sources.md) | every data source, its licence, and what it unlocked |
| [docs/coverage-ledger.md](docs/coverage-ledger.md) | every language on the radar and where it stands |
| [docs/english-accents.md](docs/english-accents.md) | how the English bundles were rebuilt by accent |
| [docs/distill-audit.md](docs/distill-audit.md) | how the model-guessed rows of the old expanded tier were tested, and what the tests found |
| [docs/measuring-pronunciations.md](docs/measuring-pronunciations.md) | how to tell whether a pronunciation is right |
| [docs/espeak-data-verification.md](docs/espeak-data-verification.md) | how espeak-ng-data can verify a bundle without being its source |
| [docs/byt5-training-evaluation.md](docs/byt5-training-evaluation.md) | how the neural models were trained and how well they did |
| [docs/releasing.md](docs/releasing.md) | how a release is built, checked and cut |
| [floravox examples](https://github.com/AACTools/floravox/tree/main/examples) | Python and Node.js examples for the neural models |

## License

The build code here is Apache-2.0 OR MIT. Each bundle carries its data source's licence, recorded in `lexicons.json` and in the NOTICE inside the bundle. For 165 of the 167 bundles the data is Wiktionary's, CC BY-SA 4.0; `en-cmudict` is BSD-style and `tn` is CC0-1.0. The gruut packages behind twelve bundles are MIT. No GPL data is included, and nothing non-commercial.
