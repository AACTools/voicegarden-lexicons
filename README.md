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

`lexicons.json` lists every bundle with its download URL, SHA-256, size, entry count and licence. Two more fields spare a consumer from opening the bundle: `phones` is every distinct token of the lexicon, sorted, and `conventions` is the build's note on how that language's notation is written and where it came from (null where there is none).

## Coverage

Two numbers matter: how many words a bundle holds, and how much running text those words cover. The second is the one that decides what a voice can say on a given sentence.

### How large

<!-- sizes:start -->
The current build has 167 bundles with 4,292,640 words in all. Half of the bundles hold fewer than 1,300 words; 11 hold 100,000 or more. [Every bundle is listed below](#all-bundles), with its language name; each code there links to that bundle in the latest release.
<!-- sizes:end -->

### How much running text a dictionary answers

A dictionary helps only for the words it contains. `scripts/scope_vocabulary.py` measures how often that is: it takes random articles from each language's Wikipedia, lists the words, and counts the share the bundle's dictionary answers. What it cannot answer goes to the bundle's guesser, which is right some of the time. That rate is the bundle's `phonetisaurus.exact_match` in `lexicons.json`.

| Bundle | Dictionary answers | Guesser right on held-out words |
|---|---|---|
| de | 79.8% | 86.2% |
| lv | 71.5% | 82.3% |
| ga | 65.5% | 35.2% |
| tn | 65.4% | 92.9% |
| et | 63.8% | 92.0% |
| hu | 59.6% | 97.1% |
| af | 50.4% | 65.5% |
| ka | 43.4% | 99.8% |
| no | 42.3% | 75.0% |
| lb | 40.3% | 50.0% |
| ne | 34.4% | 72.4% |
| sq | 24.8% | 75.7% |
| kk | 13.9% | 40.0% |
| ku | 11.3% | 87.6% |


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
- **`et`** has 33k rows from our own forced alignment of Common Voice, made the way `lv`'s was.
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
- **Keys with a space in them are gone** from twelve dictionaries (29,940 rows in all), because no per-token lookup reaches them. `vi` changes most, from 28,662 to 6,627 words. [docs/data-sources.md](docs/data-sources.md) lists the twelve.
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

## All bundles

The base tier, as `lexicons.json` lists it, sorted by code. A code links to that bundle in the latest
release, so the link is right whichever release is current; the word counts are those of the build this
README was last updated for. Each bundle's source and licence are in the NOTICE inside it, and in
`lexicons.json`. The bundles that exist only in the expanded tier are named in
[The expanded tier](#the-expanded-tier).

<!-- bundles:start -->
| Code | Language | BCP-47 | Words |
|---|---|---|---|
| [`ab`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ab.tar.gz) | Abkhaz | `ab` | 1,048 |
| [`ady`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ady.tar.gz) | West Circassian | `ady` | 5,107 |
| [`aeb`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/aeb.tar.gz) | Tunisian Arabic | `aeb` | 606 |
| [`af`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/af.tar.gz) | Afrikaans | `af` | 2,202 |
| [`afb`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/afb.tar.gz) | Gulf Arabic | `afb` | 573 |
| [`aii`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/aii.tar.gz) | Assyrian Neo-Aramaic | `aii` | 5,095 |
| [`ain`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ain.tar.gz) | Ainu | `ain` | 630 |
| [`akk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/akk.tar.gz) | Akkadian | `akk` | 708 |
| [`amf`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/amf.tar.gz) | Hamer-Banna | `amf` | 602 |
| [`apc`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/apc.tar.gz) | Levantine Arabic | `apc` | 522 |
| [`ara`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ara.tar.gz) | Arabic | `ar` | 14,272 |
| [`arz`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/arz.tar.gz) | Egyptian Arabic | `arz` | 991 |
| [`az`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/az.tar.gz) | Azerbaijani | `az` | 6,121 |
| [`ba`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ba.tar.gz) | Bashkir | `ba` | 2,495 |
| [`bbl`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/bbl.tar.gz) | Bats | `bbl` | 507 |
| [`be`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/be.tar.gz) | Belarusian | `be` | 10,140 |
| [`ben-Rarh`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ben-Rarh.tar.gz) | Bengali (Rarh) | `bn` | 6,137 |
| [`bg`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/bg.tar.gz) | Bulgarian | `bg` | 49,115 |
| [`blc`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/blc.tar.gz) | Nuxalk | `blc` | 713 |
| [`br`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/br.tar.gz) | Breton | `br` | 929 |
| [`ca`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ca.tar.gz) | Catalan | `ca` | 8,633 |
| [`cbk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/cbk.tar.gz) | Chavacano | `cbk` | 670 |
| [`ce`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ce.tar.gz) | Chechen | `ce` | 547 |
| [`ckb`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ckb.tar.gz) | Central Kurdish | `ckb` | 1,118 |
| [`cop`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/cop.tar.gz) | Coptic | `cop` | 628 |
| [`cs`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/cs.tar.gz) | Czech | `cs` | 43,987 |
| [`cub`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/cub.tar.gz) | Cubeo | `cub` | 656 |
| [`cy`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/cy.tar.gz) | Welsh | `cy` | 14,579 |
| [`dan`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/dan.tar.gz) | Danish | `da` | 4,313 |
| [`de`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/de.tar.gz) | German | `de-DE` | 306,939 |
| [`egl`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/egl.tar.gz) | Emilian | `egl` | 2,433 |
| [`ell`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ell.tar.gz) | Greek | `el` | 19,008 |
| [`en`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en.tar.gz) | English (US) | `en-US` | 167,058 |
| [`en-AU`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-AU.tar.gz) | English (Australia) | `en-AU` | 5,507 |
| [`en-CA`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-CA.tar.gz) | English (Canada) | `en-CA` | 4,791 |
| [`en-GB`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-GB.tar.gz) | English (UK) | `en-GB` | 122,738 |
| [`en-IE`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-IE.tar.gz) | English (Ireland) | `en-IE` | 356 |
| [`en-IN`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-IN.tar.gz) | English (India) | `en-IN` | 623 |
| [`en-NZ`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-NZ.tar.gz) | English (New Zealand) | `en-NZ` | 3,776 |
| [`en-SG`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-SG.tar.gz) | English (Singapore) | `en-SG` | 221 |
| [`en-Scotland`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-Scotland.tar.gz) | English (Scotland) | `en-Scotland` | 2,543 |
| [`en-ZA`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-ZA.tar.gz) | English (South Africa) | `en-ZA` | 108 |
| [`en-cmudict`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/en-cmudict.tar.gz) | English (CMUDict, ARPABET→IPA) | `en-US` | 135,166 |
| [`es`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/es.tar.gz) | Spanish | `es-ES` | 595,857 |
| [`et`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/et.tar.gz) | Estonian | `et` | 35,546 |
| [`eu`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/eu.tar.gz) | Basque | `eu` | 11,977 |
| [`fa`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/fa.tar.gz) | Persian | `fa` | 54,964 |
| [`fax`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/fax.tar.gz) | Fala | `fax` | 672 |
| [`fin`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/fin.tar.gz) | Finnish | `fi` | 173,498 |
| [`fr`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/fr.tar.gz) | French | `fr-FR` | 148,851 |
| [`frr`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/frr.tar.gz) | North Frisian | `frr` | 527 |
| [`ga`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ga.tar.gz) | Irish | `ga` | 9,546 |
| [`gag`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/gag.tar.gz) | Gagauz | `gag` | 545 |
| [`gho`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/gho.tar.gz) | Ghomara | `gho` | 1,612 |
| [`gsw`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/gsw.tar.gz) | Alemannic German | `gsw` | 522 |
| [`gu`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/gu.tar.gz) | Gujarati | `gu` | 7,559 |
| [`guw`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/guw.tar.gz) | Gun | `guw` | 605 |
| [`gv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/gv.tar.gz) | Manx | `gv` | 709 |
| [`heb`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/heb.tar.gz) | Hebrew | `he` | 2,872 |
| [`hin`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/hin.tar.gz) | Hindi | `hi` | 30,379 |
| [`hr`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/hr.tar.gz) | Croatian (Latin script) | `hr` | 26,346 |
| [`hu`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/hu.tar.gz) | Hungarian | `hu` | 66,254 |
| [`huu`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/huu.tar.gz) | Murui Huitoto | `huu` | 548 |
| [`ia`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ia.tar.gz) | Interlingua | `ia` | 542 |
| [`iba`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/iba.tar.gz) | Iban | `iba` | 747 |
| [`ind`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ind.tar.gz) | Indonesian | `id` | 17,810 |
| [`isl`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/isl.tar.gz) | Icelandic | `is` | 15,592 |
| [`it`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/it.tar.gz) | Italian | `it-IT` | 91,133 |
| [`ja`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ja.tar.gz) | Japanese | `ja` | 59,525 |
| [`jje`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/jje.tar.gz) | Jeju | `jje` | 1,187 |
| [`ka`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ka.tar.gz) | Georgian | `ka` | 22,010 |
| [`kaw`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kaw.tar.gz) | Old Javanese | `kaw` | 1,022 |
| [`kbd`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kbd.tar.gz) | East Circassian | `kbd` | 908 |
| [`ket`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ket.tar.gz) | Ket | `ket` | 721 |
| [`khb`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/khb.tar.gz) | Lü | `khb` | 529 |
| [`kk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kk.tar.gz) | Kazakh | `kk` | 2,196 |
| [`kld`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kld.tar.gz) | Gamilaraay | `kld` | 531 |
| [`klj`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/klj.tar.gz) | Khalaj | `klj` | 954 |
| [`kne`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kne.tar.gz) | Kankanaey | `kne` | 827 |
| [`ko`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ko.tar.gz) | Korean | `ko` | 34,098 |
| [`kok`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kok.tar.gz) | Konkani | `kok` | 834 |
| [`kpv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kpv.tar.gz) | Komi-Zyrian | `kpv` | 953 |
| [`krl`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/krl.tar.gz) | Karelian | `krl` | 721 |
| [`ks`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ks.tar.gz) | Kashmiri | `ks` | 1,343 |
| [`ku`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ku.tar.gz) | Kurdish (Kurmanji, Latin script) | `ku` | 2,291 |
| [`kw`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/kw.tar.gz) | Cornish | `kw` | 1,214 |
| [`ky`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ky.tar.gz) | Kyrgyz | `ky` | 1,049 |
| [`la`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/la.tar.gz) | Latin | `la` | 72,783 |
| [`lb`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/lb.tar.gz) | Luxembourgish | `lb` | 3,797 |
| [`lij`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/lij.tar.gz) | Ligurian | `lij` | 886 |
| [`lo`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/lo.tar.gz) | Lao | `lo` | 2,317 |
| [`lt`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/lt.tar.gz) | Lithuanian | `lt` | 25,432 |
| [`ltg`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ltg.tar.gz) | Latgalian | `ltg` | 521 |
| [`lv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/lv.tar.gz) | Latvian | `lv` | 42,854 |
| [`mak`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mak.tar.gz) | Makasar | `mak` | 1,587 |
| [`mch`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mch.tar.gz) | Ye'kwana | `mch` | 1,965 |
| [`mh`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mh.tar.gz) | Marshallese | `mh` | 1,057 |
| [`mhr`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mhr.tar.gz) | Eastern Mari | `mhr` | 770 |
| [`mk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mk.tar.gz) | Macedonian | `mk` | 63,424 |
| [`ml`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ml.tar.gz) | Malayalam | `ml` | 9,477 |
| [`mnc`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mnc.tar.gz) | Manchu | `mnc` | 1,562 |
| [`mqs`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mqs.tar.gz) | West Makian | `mqs` | 807 |
| [`mt`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/mt.tar.gz) | Maltese | `mt` | 15,789 |
| [`nap`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/nap.tar.gz) | Neapolitan | `nap` | 530 |
| [`nci`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/nci.tar.gz) | Classical Nahuatl | `nci` | 2,330 |
| [`ne`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ne.tar.gz) | Nepali | `ne` | 2,097 |
| [`niv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/niv.tar.gz) | Nivkh | `niv` | 644 |
| [`nl`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/nl.tar.gz) | Dutch | `nl-NL` | 70,493 |
| [`no`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/no.tar.gz) | Norwegian (Bokmål) | `no` | 10,468 |
| [`nob`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/nob.tar.gz) | Norwegian Bokmal | `nb` | 10,468 |
| [`nv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/nv.tar.gz) | Navajo | `nv` | 1,111 |
| [`oc`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/oc.tar.gz) | Occitan | `oc` | 1,081 |
| [`okm`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/okm.tar.gz) | Middle Korean | `okm` | 588 |
| [`om`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/om.tar.gz) | Oromo | `om` | 554 |
| [`or`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/or.tar.gz) | Odia | `or` | 2,026 |
| [`osp`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/osp.tar.gz) | Old Spanish | `osp` | 750 |
| [`pam`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/pam.tar.gz) | Kapampangan | `pam` | 839 |
| [`pms`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/pms.tar.gz) | Piedmontese | `pms` | 918 |
| [`pol`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/pol.tar.gz) | Polish | `pl` | 146,081 |
| [`pot`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/pot.tar.gz) | Potawatomi | `pot` | 677 |
| [`pt`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/pt.tar.gz) | Portuguese | `pt-PT` | 64,757 |
| [`rgn`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/rgn.tar.gz) | Romagnol | `rgn` | 815 |
| [`rif`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/rif.tar.gz) | Tarifit | `rif` | 1,788 |
| [`ron`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ron.tar.gz) | Romanian | `ro` | 8,936 |
| [`rsk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/rsk.tar.gz) | Pannonian Rusyn | `rsk` | 8,218 |
| [`ru`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ru.tar.gz) | Russian | `ru-RU` | 545,315 |
| [`sc`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sc.tar.gz) | Sardinian | `sc` | 711 |
| [`sd`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sd.tar.gz) | Sindhi | `sd` | 846 |
| [`shi`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/shi.tar.gz) | Tashelhit | `shi` | 799 |
| [`si`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/si.tar.gz) | Sinhalese | `si` | 874 |
| [`sjd`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sjd.tar.gz) | Kildin Sami | `sjd` | 759 |
| [`sjs`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sjs.tar.gz) | Senhaja de Srair | `sjs` | 849 |
| [`slk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/slk.tar.gz) | Slovak | `sk` | 15,602 |
| [`slv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/slv.tar.gz) | Slovenian | `sl` | 5,088 |
| [`sq`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sq.tar.gz) | Albanian | `sq` | 4,866 |
| [`sr`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sr.tar.gz) | Serbian (Cyrillic script) | `sr` | 23,169 |
| [`srn`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/srn.tar.gz) | Sranan Tongo | `srn` | 728 |
| [`stq`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/stq.tar.gz) | Saterland Frisian | `stq` | 836 |
| [`sv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sv.tar.gz) | Swedish | `sv-SE` | 22,766 |
| [`sw`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/sw.tar.gz) | Swahili | `sw` | 81,219 |
| [`syc`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/syc.tar.gz) | Classical Syriac | `syc` | 2,542 |
| [`szy`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/szy.tar.gz) | Sakizaya | `szy` | 696 |
| [`taa`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/taa.tar.gz) | Lower Tanana | `taa` | 2,137 |
| [`tam`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tam.tar.gz) | Tamil | `ta` | 10,095 |
| [`tfn`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tfn.tar.gz) | Dena'ina | `tfn` | 1,043 |
| [`tft`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tft.tar.gz) | Ternate | `tft` | 1,264 |
| [`tk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tk.tar.gz) | Turkmen | `tk` | 545 |
| [`tn`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tn.tar.gz) | Tswana | `tn` | 1,974 |
| [`tpw`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tpw.tar.gz) | Old Tupi | `tpw` | 821 |
| [`tsg`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tsg.tar.gz) | Tausug | `tsg` | 1,145 |
| [`ttj`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/ttj.tar.gz) | Tooro | `ttj` | 582 |
| [`tur`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tur.tar.gz) | Turkish | `tr` | 11,436 |
| [`tyv`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tyv.tar.gz) | Tuvan | `tyv` | 540 |
| [`tzm`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/tzm.tar.gz) | Central Atlas Tamazight | `tzm` | 615 |
| [`uby`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/uby.tar.gz) | Ubykh | `uby` | 1,332 |
| [`udm`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/udm.tar.gz) | Udmurt | `udm` | 1,214 |
| [`uk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/uk.tar.gz) | Ukrainian | `uk` | 53,971 |
| [`urd`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/urd.tar.gz) | Urdu | `ur` | 6,296 |
| [`urk`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/urk.tar.gz) | Urak Lawoi' | `urk` | 670 |
| [`uz`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/uz.tar.gz) | Uzbek | `uz` | 521 |
| [`vi`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/vi.tar.gz) | Vietnamese (Hanoi) | `vi` | 6,627 |
| [`vo`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/vo.tar.gz) | Volapük | `vo` | 1,008 |
| [`wlm`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/wlm.tar.gz) | Middle Welsh | `wlm` | 836 |
| [`xh`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/xh.tar.gz) | Xhosa | `xh` | 933 |
| [`yue`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/yue.tar.gz) | Cantonese (Han script) | `yue` | 239,706 |
| [`yur`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/yur.tar.gz) | Yurok | `yur` | 617 |
| [`zh`](https://github.com/AACTools/voicegarden-lexicons/releases/latest/download/zh.tar.gz) | Mandarin Chinese (Han script, traditional and simplified) | `zh-CN` | 274,813 |
<!-- bundles:end -->

## License

The build code here is Apache-2.0 OR MIT. Each bundle carries its data source's licence, recorded in `lexicons.json` and in the NOTICE inside the bundle. For 165 of the 167 bundles the data is Wiktionary's, CC BY-SA 4.0; `en-cmudict` is BSD-style and `tn` is CC0-1.0. The gruut packages behind twelve bundles are MIT. No GPL data is included, and nothing non-commercial.
