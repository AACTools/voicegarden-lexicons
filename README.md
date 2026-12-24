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

`lexicons.json` lists every bundle with its download URL, SHA-256, size, entry count, and license. The manifest carries 167 bundles, 4,289,781 entries in all; the largest:

| Bundle | Entries | | Bundle | Entries |
|---|---|---|---|---|
| es | 595,857 | | hu | 67,835 |
| ru | 545,315 | | pt | 64,757 |
| de | 306,939 | | mk | 63,424 |
| zh | 274,813 | | ja | 59,525 |
| yue | 239,706 | | uk | 55,209 |
| fin | 174,010 | | fa | 54,964 |
| en | 167,058 | | bg | 49,115 |
| fr | 148,851 | | cs | 43,987 |
| pol | 146,081 | | lv | 42,882 |
| en-cmudict | 135,166 | | ko | 35,159 |
| en-GB | 122,738 | | hin | 30,379 |
| it | 91,133 | | vi | 28,662 |
| sw | 81,219 | | hr | 26,346 |
| la | 72,783 | | lt | 25,748 |
| nl | 70,493 | | ka | 24,647 |
| hu | 67,835 | | mt | 15,789 |
| pt | 64,757 | | slk | 15,602 |
| mk | 63,424 | | cy | 14,579 |
| ja | 59,525 | | ara | 14,272 |
| uk | 55,209 | | eu | 11,977 |
Plus the gruut-sourced ca, cs, sw, and the staging unions de, fa, fr, it, nl (gruut's rows with Wiktionary's for the words it lacks; sv builds from the folded staging union). The `af`–`yue` bundles are WikiPron scrapes of Wiktionary (CC BY-SA 4.0), keyed to the locale codes of the piper voices that need them; `hu`, `ka`, and `ko` come from the fuller kaikki.org Wiktionary extraction (with per-language convention folds for Georgian and Korean); `ku` adds a kaikki Kurmanji fill; `tn` is alignment-harvested from VoxCommunis' CC0 alignments of Common Voice (words attested at least twice in validated audio); and `lv`'s 41k-entry fill is our own alignment campaign — MFA forced alignment of the full 199,630-clip CV 27.0 corpus, with pronunciations from a Phonetisaurus G2P trained on the bundle's kaikki seed so they inherit its conventions (100% agreement on shared words). `zh` folds Chao tone contours — including their sandhi realizations — to the tone digits the Mandarin voices expect. `zh` and `yue` ship dictionary-only (Han WFSTs are huge and weak; out-of-vocabulary words fall back char-wise to the dictionary, where every Han character carries an entry). [docs/sherpa-coverage.md](docs/sherpa-coverage.md) maps every sherpa piper voice locale to a bundle or a documented verdict (grapheme-model voices need no lexicon; the `blocked:no-data` set is now empty), and [docs/data-sources.md](docs/data-sources.md) tracks which untapped sources unlock what. *af, ku, kk, ne, tn are thin scrapes; most words fall through to the guesser.

101 Wiktionary-sourced bundles (CC BY-SA 4.0) were added on 2026-11-29 and 2026-11-30 by `scripts/onboard_batch.py`, in three harvests: the living languages' dictionaries of at least 5,000 entries, then of at least 500, then the historical, extinct and constructed ones: la 72,783, mk 63,424, ja 59,525, bg 49,115, be 10,140, rsk 8,218, az 6,121, ady 5,107, aii 5,095, syc 2,542, ba 2,495, egl 2,433, nci 2,330, lo 2,317, taa 2,137, or 2,026, mch 1,965, rif 1,788, gho 1,612, mak 1,587, mnc 1,562, ks 1,343, uby 1,332, tft 1,264, kw 1,214; and 76 more with 500 to 1,214 words each. They are in Wiktionary's own notation with stress kept, and are not in the ByT5 models until the next corpus rebuild and retrain. docs/coverage-ledger.md has every one with its score and what each harvest found.


Seventeen languages that until v0.6.1 reached a release only through the expanded tier, as a dictionary with distilled rows beside it, have plain bundles since v0.7.0, built from Wiktionary alone with a trained guesser: ara 14,272, ben-Rarh 6,137, dan 4,313, ell 19,008, fin 174,010, heb 2,872, hin 30,379, ind 17,810, isl 15,807, nob 10,468, pol 146,081, ron 8,936, slk 15,602, slv 5,088, tam 10,095, tur 11,436, urd 6,296. The eight English accents of the rebuild travel with them: en-AU 5,507, en-CA 4,791, en-NZ 3,776, en-Scotland 2,543, en-IN 623, en-IE 356, en-SG 221, en-ZA 108.

Two bundles grew the same day with readings from Unihan and CC-CEDICT, converted into the lexicons' own notation by `scripts/build_chinese_readings.py` (docs/chinese-readings.md): `zh` from 147,316 to 274,813 entries (24,245 single characters, 103,253 words in both spellings) and `yue` from 106,238 to 239,706 (13,682 single characters, 119,786 words in both spellings). CC-Canto is CC BY-SA 3.0. The `vi` bundle now reads the merged file, which carries the corrected level tone (28,662 entries). These too reach the ByT5 models with the next corpus rebuild and retrain.

English was rebuilt by accent on 2026-11-30 (`scripts/build_english_accents.py`, docs/english-accents.md). The old lexicons were the cause of English's scores: a quarter of the American rows were corrupt, more than half of both rested on pronunciations Wiktionary never labelled for any accent, and the British lexicon had no stress mark in it. `en` is now General American (163,668 words: gruut's lexicon with Wiktionary's US-labelled IPA behind it) and `en-GB` British only (79,749: it had carried 93,155 American rows). Behind each, for looking words up and never for training, come 3,390 and 42,989 backfilled words: the other accent's attested pronunciation converted by rule, kept only where espeak-ng agrees with it (measured right in 90% of attested words; docs/english-accents.md), so the bundles hold 167,058 and 122,738 entries. The Gujarati bundle carries a lookup tier in the same way: 38 number words (0-99 as CLDR spells them) and 3,319 words of running text that Wiktionary has no entry for, read alike by two rule-based readers (`scripts/backfill_gujarati.py`), so it holds 7,559 entries. Its dictionary is now the ku pattern too — WikiPron plus a 116-word kaikki fill (`scripts/harvest_kaikki.py --fit`) — and covers 24.5% of running text; the lookup rows cover a further 38% of it. Eight more accents follow, each from the pronunciations Wiktionary labels for it and too small to guess from: `en-AU` 5,507, `en-CA` 4,791, `en-NZ` 3,776, `en-Scotland` 2,543, `en-IN` 623, `en-IE` 356, `en-SG` 221, `en-ZA` 108.

## The expanded tier: 28 tags, no distilled rows

The Rust crate has a second archive, `LexiconArchive::default_expanded()`, which reads `expanded.json` from the latest release. It answers 28 tags that users fetch by: `ara`, `dan`, `deu`, `ell`, `eng-US`, `fin`, `fra`, `hin`, `isl`, `nob`, `pol`, `por-BR`, `por-PT`, `spa-ES`, `spa-LatAm`, `swe`, `tur`, and eleven more.

Until v0.6.1 each of those bundles was a dictionary plus rows distilled by the ByT5 models of August: pronunciations that a small and a tiny model agreed on, for common words no dictionary had. **v0.7.0 ships none of those rows: every row in a release now comes from a dictionary.** Their audit ([docs/distill-audit.md](docs/distill-audit.md), 200 held-out words per language) found the agreed pronunciations right for most of the languages it measured, 81% to 100% for seven of the eleven, and Turkish 52% as a string match but 93% once convention differences are folded. Three were weak: American English 62%, Hebrew 27%, Norwegian 0%, the last two on small samples. They came from models older than the ones published until today, and the current models fill a missing word at run time better than any of them: on the same held-out words, the published small model spells to sound at 66.3% and the current one at 86.7%. The same agreement rule, measured again in November on other languages' missing words, was right 33% to 73% of the time, at or below the bundle's own guesser ([docs/data-sources.md](docs/data-sources.md)).

What each tag is since v0.7.0:

- **Seventeen are base bundles of the same tag** (`ara`, `dan`, `fin`, `pol`, `tur`, ...): new in `lexicons.json`, built from Wiktionary alone.
- **Eleven keep a bundle of their own under the old tag**, built from the same staging lexicon as before: `deu`, `fas` and `fra`, gruut with Wiktionary's rows for the words it lacks, the lexicon the base `de`, `fa` and `fr` take too, built from the same staging file (306,939 rows for German, against 277,912 gruut-only); `ita`, `nld`, `swe`, `por-PT` and `spa-ES`, the base `it`, `nl`, `sv`, `pt` and `es` under another tag; `por-BR` and `spa-LatAm`, Wiktionary's Brazilian and Latin American pronunciations; and `eng-US`, the base `en`'s rows under that tag, pair tables included. v0.6.1's `expanded.json` licensed ten of these as MIT; their rows are Wiktionary's, CC BY-SA 4.0, and the manifest says so now.

Whether to rebuild the tier with the current models, admitting rows only on a rule measured on held-out words, or to retire it and let the models fill gaps at run time, is [#14](https://github.com/AACTools/voicegarden-lexicons/issues/14). The method and the per-language results of the distilled rows are kept in [docs/distill-audit.md](docs/distill-audit.md).

Releases are built and cut locally, both tiers, and pass `make check-release` before their tag is pushed: [docs/releasing.md](docs/releasing.md). The same files are on the Hub as the dataset [willwade/floravox-lexicons](https://huggingface.co/datasets/willwade/floravox-lexicons).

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
| [docs/distill-audit.md](docs/distill-audit.md) | how the distilled rows of the old expanded tier were tested (August 2026): per-language accuracy, the double-check filter, and the ten languages we rejected; no release has shipped them since v0.7.0 |
| [docs/releasing.md](docs/releasing.md) | how a release is built and cut, both tiers, and gated before its tag is pushed |
| [docs/byt5-training-evaluation.md](docs/byt5-training-evaluation.md) | how the ByT5 models were trained and how well it worked (v1 + v2 harmonized retrain) |
| [docs/coverage-ledger.md](docs/coverage-ledger.md) | which languages exist for this project and where each stands: in the corpus, absent, thin; `audit/coverage-ledger.json` |
| [docs/measuring-pronunciations.md](docs/measuring-pronunciations.md) | how to tell a pronunciation is right: exact string match measures notation; a scorer by articulatory features; what a fair comparison needs |
| [floravox examples](https://github.com/AACTools/floravox/tree/main/examples) | Python and Node.js examples for ByT5 ONNX inference |

## License

The build code here is Apache-2.0 OR MIT. Each bundle carries its data source's license, recorded in `lexicons.json` and the NOTICE inside the bundle. No GPL data is included.
