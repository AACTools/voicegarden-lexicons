# voicegarden-lexicons

Pronunciation dictionaries for text to speech, published under permissive licenses. Part of the [VoiceGarden](https://github.com/AACTools) group.

To speak a word out loud, a speech engine first needs to know how to pronounce it. The usual way is a lookup table: the word on one side, its sounds written as phonemes on the other. The tool most projects reach for, espeak-ng, generates those sounds with rules, but it is GPL licensed, so projects that ship Apache-2.0 or MIT code cannot include it. sherpa-onnx is removing it for that reason ([k2-fsa/sherpa-onnx#3731](https://github.com/k2-fsa/sherpa-onnx/issues/3731)). This archive publishes MIT and BSD pronunciation dictionaries you can ship instead, one bundle per language.

## What is in a bundle

Each bundle is a `<lang>.tar.gz` with five files:

| File | What it is |
|---|---|
| `<lang>.fst` + `<lang>.pho` | the dictionary itself: each word mapped to its phonemes, in floravox's fast-lookup format |
| `phonetisaurus.fst` | a model that guesses pronunciations for words the dictionary does not contain |
| `lexicon.txt` | the same dictionary as plain text (`word<TAB>phonemes`), in the format sherpa-onnx reads, so Python, C, C++, and Node programs can use it directly |
| `NOTICE` | where the data came from and its license |

`lexicons.json` lists every bundle with its download URL, SHA-256, size, entry count, and license. The manifest carries 150 bundles; the largest:

| Bundle | Entries | | Bundle | Entries |
|---|---|---|---|---|
| es | 595,857 | | lt | 25,748 |
| ru | 545,315 | | ka | 24,647 |
| de | 277,912 | | sr | 23,169 |
| en | 167,058 | | sv | 22,766 |
| zh | 274,813 | | mt | 15,789 |
| en-cmudict | 135,166 | | cy | 14,579 |
| en-GB | 122,738 | | eu | 11,977 |
| yue | 239,706 | | ga | 9,546 |
| it | 91,133 | | ml | 9,477 |
| fr | 90,114 | | ca | 8,633 |
| sw | 81,219 | | sq | 4,866 |
| nl | 70,493 | | gu | 4,086 |
| hu | 67,835 | | lb | 3,797 |
| pt | 64,757 | | et | 2,747 |
| uk | 55,209 | | no | 10,707 |
| fa | 47,143 | | ku | 2,559 * |
| cs | 43,987 | | kk | 2,259 * |
| lv | 42,919 | | ne | 2,135 * |
| ko | 35,159 | | af | 2,303 * |
| vi | 28,662 | | tn | 1,974 * |
| hr | 26,346 | | | |
Plus the gruut-sourced ca, cs, fa, it, nl, sw (sv builds from the folded staging union). The `af`–`yue` bundles are WikiPron scrapes of Wiktionary (CC BY-SA 4.0), keyed to the locale codes of the piper voices that need them; `hu`, `ka`, and `ko` come from the fuller kaikki.org Wiktionary extraction (with per-language convention folds for Georgian and Korean); `ku` adds a kaikki Kurmanji fill; `tn` is alignment-harvested from VoxCommunis' CC0 alignments of Common Voice (words attested at least twice in validated audio); and `lv`'s 41k-entry fill is our own alignment campaign — MFA forced alignment of the full 199,630-clip CV 27.0 corpus, with pronunciations from a Phonetisaurus G2P trained on the bundle's kaikki seed so they inherit its conventions (100% agreement on shared words). `zh` folds Chao tone contours — including their sandhi realizations — to the tone digits the Mandarin voices expect. `zh` and `yue` ship dictionary-only (Han WFSTs are huge and weak; out-of-vocabulary words fall back char-wise to the dictionary, where every Han character carries an entry). [docs/sherpa-coverage.md](docs/sherpa-coverage.md) maps every sherpa piper voice locale to a bundle or a documented verdict (grapheme-model voices need no lexicon; the `blocked:no-data` set is now empty), and [docs/data-sources.md](docs/data-sources.md) tracks which untapped sources unlock what. *af, ku, kk, ne, tn are thin scrapes; most words fall through to the guesser.

101 Wiktionary-sourced bundles (CC BY-SA 4.0) were added on 2026-11-29 and 2026-11-30 by `scripts/onboard_batch.py`, in three harvests: the living languages' dictionaries of at least 5,000 entries, then of at least 500, then the historical, extinct and constructed ones: la 72,783, mk 63,424, ja 59,525, bg 49,115, be 10,140, rsk 8,218, az 6,121, ady 5,107, aii 5,095, syc 2,542, ba 2,495, egl 2,433, nci 2,330, lo 2,317, taa 2,137, or 2,026, mch 1,965, rif 1,788, gho 1,612, mak 1,587, mnc 1,562, ks 1,343, uby 1,332, tft 1,264, kw 1,214; and 76 more with 500 to 1,214 words each. They are in Wiktionary's own notation with stress kept, and are not in the ByT5 models until the next corpus rebuild and retrain. docs/coverage-ledger.md has every one with its score and what each harvest found.


Two bundles grew the same day with readings from Unihan and CC-CEDICT, converted into the lexicons' own notation by `scripts/build_chinese_readings.py` (docs/chinese-readings.md): `zh` from 147,316 to 274,813 entries (24,245 single characters, 103,253 words in both spellings) and `yue` from 106,238 to 239,706 (13,682 single characters, 119,786 words in both spellings). CC-Canto is CC BY-SA 3.0. The `vi` bundle now reads the merged file, which carries the corrected level tone (28,662 entries). These too reach the ByT5 models with the next corpus rebuild and retrain.

English was rebuilt by accent on 2026-11-30 (`scripts/build_english_accents.py`, docs/english-accents.md). The old lexicons were the cause of English's scores: a quarter of the American rows were corrupt, more than half of both rested on pronunciations Wiktionary never labelled for any accent, and the British lexicon had no stress mark in it. `en` is now General American (163,668 words: gruut's lexicon with Wiktionary's US-labelled IPA behind it) and `en-GB` British only (79,749: it had carried 93,155 American rows). Behind each, for looking words up and never for training, come 3,390 and 42,989 backfilled words: the other accent's attested pronunciation converted by rule, kept only where espeak-ng agrees with it (measured right in 90% of attested words; docs/english-accents.md), so the bundles hold 167,058 and 122,738 entries. Eight more accents follow, each from the pronunciations Wiktionary labels for it and too small to guess from: `en-AU` 5,507, `en-CA` 4,791, `en-NZ` 3,776, `en-Scotland` 2,543, `en-IN` 623, `en-IE` 356, `en-SG` 221, `en-ZA` 108.

## Expanded bundles: filling in the missing words

Every dictionary has gaps. The words it lacks are often ordinary ones, and each missing word means the speech engine has to guess the pronunciation at runtime, which is slower and more error-prone than a lookup.

For 28 languages we filled those gaps ahead of time. The process had three steps:

1. We took frequency lists of the most common words in each language and picked out the ones missing from the dictionary.
2. We asked two neural networks (the [ByT5 G2P models](https://huggingface.co/willwade/byt5-g2p-multilingual), a [small](https://huggingface.co/willwade/byt5-g2p-multilingual) and a [tiny](https://huggingface.co/willwade/byt5-g2p-multilingual-tiny) version, trained independently) to pronounce each missing word. We kept a word only when both networks produced the same pronunciation. The G2P models and their [P2G inverses](https://huggingface.co/willwade/byt5-p2g-multilingual) were retrained in August 2026 on a harmonized 4.12M-pair corpus with per-language IPA conventions unified via a learned EM aligner ([training details](docs/byt5-training-evaluation.md)).
3. We tested the kept pronunciations against dictionary words the networks had never seen, to measure how often an agreed answer is actually right.

Here is what that produced. (¹ The Greek sources disagree on
transcription conventions — trill vs tap *r*, nasal retention before
voiced stops (*nd/mb* vs *d/b*), unstressed iota in hiatus — far more
than they disagree on pronunciations. Folding those conventions
(`distill_audit.py --greek-folds`) measures agreed-answer precision at
96.7%; audit 2026-09.) "Added entries" is how many new words each dictionary gained. "Measured accuracy" is the share of added pronunciations that were exactly right in that test. "Text coverage" is the share of the 50,000 most common words the dictionary can now look up, before and after.

| Bundle | Added entries | Measured accuracy | Text coverage |
|---|---|---|---|
| spa-ES | 31,964 | 100% | 75% to 98% |
| por-PT | 43,491 | 98% (estimate below) | 80% to 99% |
| deu | 37,062 | 97% | 67% to 94% |
| pol | 57,954 | 96% | 48% to 98% |
| ita | 47,365 | 96% | 49% to 88% |
| fra | 43,943 | 93% | 68% to 95% |
| tur | 46,503 | 93% | 12% to 87% |
| spa-LatAm | 51,528 | 92% (estimate below) | 55% to 97% |
| ell | 30,266 | 86% exact / 96.7% convention-folded¹ | 10% to 75% |
| swe | 22,900 | 82% | 25% to 48% |
| eng-US | 9,253 | 98% (see note) | 86% to 90% |

Three of these need an explanation:

- English scored only 62% at step 3, so we kept just the words where the Phonetisaurus guesser also agreed with the networks. That brought the measured accuracy of what ships to 98%, at the cost of keeping fewer words.
- Greek and Swedish use the same double-check.
- For por-PT and spa-LatAm we had no held-out test data, so the number shown is the agreement rate from step 2 instead of a measured accuracy. Treat those two as good but not verified.

The bundles live in `dist/expanded/` and use the same file layout as the base bundles. `expanded.json` records, for every language, how many entries came from a dictionary and how many were generated.

One honest caveat: we picked the candidate words from frequency lists, so the coverage gains partly measure our own selection. The full method, per-language test results, and the ten languages we threw away (the networks were not trained on them) are in [docs/distill-audit.md](docs/distill-audit.md).

## Quality and speed, honestly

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

Where espeak-ng still wins: raw speed on a stream of unknown words (9 ms each, no lookup needed), and it never refuses a word. Its rules produce a pronunciation for any input in any of its ~135 languages.

Where this archive wins: for the words people actually write. On random Wikipedia articles, the dictionary tier now answers 38% to 87% of words (depending on language; English 85%, Spanish 87%) in under a millionth of the time espeak needs, and the entries we added carry a measured 92-100% accuracy rate in the symbol conventions piper-family voices were trained with. The remainder falls through to the guesser and neural tiers. Two structural differences stand regardless of numbers: the data is MIT and BSD licensed, so Apache/MIT projects can ship it, and the phoneme symbols match what gruut-based voices expect, which espeak's output does not. This archive also does the reverse direction (phonemes to spelling), which espeak does not.

What we have not done: a fair accuracy comparison against espeak on the same test words. Its transcriptions use a different symbol system, so scoring it against our dictionaries measures symbol mismatch as much as quality. Doing that comparison properly needs a per-language mapping table; until then, we claim the license, the conventions, and the measured dictionary quality, not a knockout.

## Where the data comes from

| Source | License | Languages |
|---|---|---|
| [gruut](https://pypi.org/project/gruut/) | MIT | ca, cs, de, en, es, fa, fr, it, nl, pt, ru, sv, sw |
| [CMUDict](https://github.com/cmusphinx/cmudict) | BSD-style | en (alternate `en-cmudict` bundle) |
| [WikiPron](https://github.com/CUNY-CL/wikipron) (Wiktionary scrape) | CC BY-SA 4.0 | af, cy, et, eu, ga, gu, hr, kk, lb, lt, ml, mt, no, sq, sr, yue, zh, en-GB (851 rows) |
| [kaikki.org](https://kaikki.org/) (fuller Wiktionary extraction) | CC BY-SA 4.0 | hu, ka, ko, lv, ne, uk, vi, and every English bundle: en, en-GB, en-AU, en-CA, en-IE, en-IN, en-NZ, en-SG, en-Scotland, en-ZA |

gruut is the phonemizer piper's non-English voices were trained with, so its symbol choices match what those voices expect. As a check, we sampled 236,000 symbols from the German lexicon against piper's `de_DE-thorsten` voice: none failed to resolve.

Each bundle's guesser model is trained on that bundle's own dictionary, so its output uses the same symbols. Holdout scores are recorded per bundle in `lexicons.json` (German: 93.6% of held-out words pronounced exactly right, 1.4% phoneme error rate). We do not ship the separately published CMUDict guesser model because it outputs ARPABET, which does not match these IPA dictionaries.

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
| [docs/sherpa-coverage.md](docs/sherpa-coverage.md) | sherpa piper voice ↔ bundle coverage map; what's blocked and why |
| [docs/data-sources.md](docs/data-sources.md) | pronunciation-data sources: what we tapped, what unlocks what, licensing gates |
| [docs/espeak-data-verification.md](docs/espeak-data-verification.md) | what espeak-ng-data in voice archives contains, and how it can verify (never source) bundles |
| [docs/distill-audit.md](docs/distill-audit.md) | how the expanded bundles were tested: per-language accuracy, the double-check filter, and the ten languages we rejected |
| [docs/byt5-training-evaluation.md](docs/byt5-training-evaluation.md) | how the ByT5 models were trained and how well it worked (v1 + v2 harmonized retrain) |
| [docs/coverage-ledger.md](docs/coverage-ledger.md) | which languages exist for this project and where each stands: in the corpus, absent, thin; `audit/coverage-ledger.json` |
| [docs/measuring-pronunciations.md](docs/measuring-pronunciations.md) | how to tell a pronunciation is right: exact string match measures notation; a scorer by articulatory features; what a fair comparison needs |
| [floravox examples](https://github.com/AACTools/floravox/tree/main/examples) | Python and Node.js examples for ByT5 ONNX inference |

## License

The build code here is Apache-2.0 OR MIT. Each bundle carries its data source's license, recorded in `lexicons.json` and the NOTICE inside the bundle. No GPL data is included.
