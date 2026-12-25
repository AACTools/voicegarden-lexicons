# Data sources: what we tapped, what unlocks what

> **Note (2026-11-18):** the `scripts/train_byt5` / `scripts/fuzzy` code referenced below moved to the private [willwade/floravox-training](https://github.com/willwade/floravox-training) repo. This repo keeps the data pipeline.

Roadmap record for the campaign in
[#5](https://github.com/AACTools/voicegarden-lexicons/issues/5), grouped
by what each source unlocks. Licensing is the gate: bundles ship
WikiPron/kaikki/Wiktionary (CC BY-SA), gruut (CC BY-SA via Wiktionary),
CMUDict (BSD), and hand-authored entries — nothing GPL-chain, nothing
non-commercial.

## Tapped this pass (2026-11)

| source | license | unlocked | measured outcome |
|---|---|---|---|
| **kaikki.org full dumps** | CC BY-SA 4.0 (Wiktionary) | P2G paradigm coverage everywhere; hu from "narrow-blocked" | isl +5,768 inflected fills → P2G exact 7.8→12.0%, expanded bundle 43,427 entries. **hu**: 68k clean words, 94% convention agreement with SIGMORPHON, 0.000% phone drop vs piper anna — best new bundle. **ko**: 35k after `fold_korean.py` (laryngeal contrasts merged — the voice inventory distinguishes none), 0.13% drop vs kss. kat: 24.6k after fold. Caveat: en.wiktionary IPA density varies wildly by language (Swedish added only 5.6k; Finnish dump is 4.4 GB, not yet pulled). `scripts/harvest_kaikki.py` |
| **VoxCommunis TextGrids** (pacscilab/VoxCommunis) | **CC0-1.0** | pre-made MFA alignments of CV validated splits (~80 locales, CV 17–20) | `tn`: 3,495 grids → 1,974 rows (≥2 alignments each), folded, **0.000%** vs the voice — first permissive tn lexicon. `kmr` evaluated and **parked**: 10,424 rows at 0.000% voice-drop but only **72.9% exact agreement** with WikiPron on shared words (near-misses: `o`/`oː`, `r`/`ɾ`) — below the ku bundle's own 95.3% guesser, so Epitran-derived rows add noise, not coverage. `et` evaluated and **parked**: 33k rows but the cvu dictionary is broad-transcription — it *loses* the Estonian Q1/Q2/Q3 quantity system the WikiPron seed writes (`ɑː/ɑˑ`, gemination `ː`); broad→narrow folding would invent phonology (side-aware folds reach only 42.2%) — et is queued for the from-audio recipe, which emits seed conventions by construction. `kk` evaluated and **parked**: 546 rows, 63.5% agreement ceiling — Epitran-kk vs WikiPron-kaz disagree on the vowel inventory itself (ɘ/i, ø/ʏ, ə/ɤ/ɯ are distinct phonemes), not on notation. Key honest finding: grid pronunciations are **dictionary-driven** (the aligner's G2P output; audio sets timing, not phonology) — the value is a CC0 *spoken-vocabulary* filter on G2P output, not independent phonetic evidence; it pays out only where the source dictionary's conventions already match the seed's (tn: no seed; kmr/et/kk: mismatch). `scripts/harvest_voxcommunis.py` |
| **per-language convention folds** (ours) | n/a (transforms) | ka, zh, ko, uk, vi, ne, lv, sr/hr, sv, fin, af, cy, ml, no | validated against each target voice's real `tokens.txt` (recomputable: `scripts/audit_voice_tokens.py`): all ≤0.4% per-word drop (hr via the sr voice — coqui-hr-cv turned out to be a grapheme model, see [sherpa-coverage](sherpa-coverage.md)). This is the template for any future locale |
| **SIGMORPHON 2020 G2P data** | asserted Wiktionary CC BY-SA in the task paper, **no explicit LICENSE in the repo** | fold reference for geo/hun/kor/lit/vie/ice | used as convention validation only (hun 94% exact vs kaikki). **Not ingested** pending an explicit grant; kaikki reaches the same words unambiguously |

## Datasets acquired from Mozilla Data Collective: what was accepted for them

A download from Mozilla Data Collective is more than a licence. Each dataset carries the conditions the account accepted for it, and the platform's Data Consumer Terms of Use (last updated 2026-10-28) apply to every use of it. This is the record of what this repository is bound by, so that anything derived from such a download can say what it owes.

| dataset | MDC id | licence | accepted | archive (as the browser saved it) | bytes | sha256 |
|---|---|---|---|---|---|---|
| Common Voice Scripted Speech 28.0 – Estonian (`et`) | `cmxnvs2ba00c706mnvmwp7rj7` | CC0-1.0 | 2026-12-24 | `1797016675129-cv-corpus-28.0-2026-12-04-et.tar.gz` | 1,661,455,658 | `898b72aa22cca8fcbb6e86b16ec8e9f8bcf5a894f12fd534cd82f74c724cb4f8` |
| Common Voice Scripted Speech 28.0 – Irish (`ga-IE`) | `cmxnv4rh8009307o0vbzhv2pq` | CC0-1.0 | 2026-12-24 | `1797016899832-cv-corpus-28.0-2026-12-04-ga-IE.tar.gz` | 382,131,671 | `66f6ea42e86f2c885d4ec03c411862b89a40fbba5a95a96b6fab99dbc02b146c` |

Both unpack to `cv-corpus-28.0-2026-12-04/{et,ga-IE}/` and hold 28,359 and 13,266 validated clips.

The conditions accepted for both, as the agreement displayed them on 2026-12-24:

- **Additional conditions.** "Common Voice datasets are updated quarterly. Each new release removes data from contributors who have asked to be deleted. By downloading, you agree to replace older versions with the latest release once it is published."
- **Restrictions / special constraints.** "Do not use this dataset to clone or imitate any speaker's voice."
- **Forbidden usage.** "It is forbidden to attempt to determine the identity of speakers in the Common Voice datasets. It is forbidden to re-host or re-share this dataset."

The platform terms add that a dataset may not be mirrored or hosted anywhere but the platform, except as its licence permits (2(b)(ix)); that a data consumer may not try to re-identify a contributor (2(b)(viii)); that a dataset may be used only for the purposes its licence sets out (Appendix 1, 5); and that "any synthetic data, derivative datasets, or model outputs generated using the Dataset … are clearly disclosed to downstream users as machine-generated" (Appendix 1, 10). The Estonian dataset page describes the intended use as "training and evaluating automatic speech recognition (ASR) models", and "applications relating to computer-aided language learning (CALL) or language or heritage revitalisation".

The account holder's reading, recorded 2026-12-24: a pronunciation lexicon for native speakers who cannot speak is language revitalisation, one of the uses the page lists, so the alignment campaigns are taken to fall within the licence's purposes. It is a reading of the licence, not a legal opinion.

What that means for this repository:

- **No audio is hosted or shipped.** A download sits in the account's Downloads folder, with an extracted copy under `runs-cv-scope/` (gitignored). What a bundle may carry from it is derived rows, a word and its pronunciation: no clip, sentence or speaker identifier.
- **A superseded download is deleted.** When a newer release of a locale is published the older archive and its extracted copy are removed, and the rows derived from it are made again from the newer release or dropped.
- **Derived rows say what they are.** A row from an alignment campaign is machine-generated, and its bundle's NOTICE says so beside the licence.

The Latvian campaign's download (CV 27.0, 2026-11-20) came from MDC as well. Its archive, hash and conditions were not recorded at the time. Its 41k derived rows are labelled machine-generated in the `lv` bundle's NOTICE.

## Next, highest leverage first

0. **ByT5 v3 retraining prep (DONE — corpus built)**: `langs.json`
   carries 149 languages (7 new); `scripts/train_byt5/build_corpus.py`
   rebuilt the corpus from the folded staging unions: **4.31M train
   rows over 151 languages** (v2: 4.12M/136), and the phone inventory
   dropped 7,574 → **1,672 symbols** — the v2 corpus was carrying
   duplicate unfolded conventions (the same contamination class the
   review loop removed from the bundles; the builder no longer re-reads
   raw kaikki.tsv over the folded merges). New languages: hun 66k,
   kor 34k, kat 24k, ukr 54k, vie 28k, nep 2k, lav 1.7k; grown: lt
   25k, it 89k, nl 69k, fin 170k, isl 15k. **Training run
   (2026-11-28/29):** all four models are trained and evaluated, not yet
   published. G2P held-out micro exact 0.856 (small) and 0.808 (tiny)
   against v2's 0.701 and 0.656; P2G 0.758 and 0.697 against 0.428 and
   0.357; round trip "broken" 9.9% and 16.0% (macro) against 23.3% and
   30.7% (the public repos' ONNX; for tiny that is the 2026-11-17 model,
   not v2). What is still weak, and every caveat: docs/byt5-training-
   evaluation.md ("v3: training run"). Found on the way: **Russian,
   Czech, Catalan and Swahili have never been in the corpus** — their
   staging folders hold only gruut.tsv, and the builder reads
   merged.tsv. **Staged and rebuilt 2026-11-29:** rus, ces, cat and swa
   are in the corpus now (157 languages, 5,105,454 entries, the 153
   earlier languages' splits unchanged). **v4**, the run to publish,
   trains on it. `langs.json` now resolves every corpus tag: eight were
   missing (kaz, kur, lit, tsn and the four just staged), and `wuu` was
   tagged as Wutunhua. **The public model repos hold two generations:** a
   `model.safetensors` from 2026-08-31 beside a 2026-11-17 model titled
   "v3" in `pytorch_model.bin`, the config and `onnx/` — the same
   weights for the small sizes, different models for the tiny ones, and
   the name this run has been going by. Settle that before publishing
   anything (docs/byt5-training-evaluation.md, "What the public model
   repos contain").
   **Corpus rebuilt again (2026-11-27)**: 153 languages / 4.45M entries
   (test 45,020, val 44,174, train 4.36M). Now includes `kur` and `tsn`
   (which had no `merged.tsv` for the builder to see — so v2 had no P2G
   for ku or tn at all) and the rows added since the previous build:
   lav +41,215 (CV alignment fill), nob +7,993 (kaikki), afr +230.
   **The evaluation split changed.** The old one was an alphabetical
   head slice — deliberately, to keep near-duplicate spellings together —
   at the cost of being every language's shortest early-alphabet words
   (86–100% of test words shared one first letter; Hungarian's test set
   was suffix entries only). It is now alphabetical word *families*
   (shared 3-letter key; one Han character; two Hangul syllables)
   assigned at random, seeded per language, with bound morphemes kept
   for training only. Measured with the same exact test on all four
   schemes — share of test words with an edit-distance-1 neighbour in
   TRAIN, mean over eng/deu/fra/swe/nob/lav/spa/cmn:

   | scheme | neighbour in train | most common first letter |
   |---|---|---|
   | per-word random | 74% | 10–16% |
   | head slice (old) | 40% | 86–100% |
   | fixed 25-word blocks | 47% | 10–50% |
   | **word families (new)** | **44%** | **10–39%** |

   Families leak about as much as the old slice while removing its bias.
   The residue is not mostly morphology — in a 100k-word dictionary most
   words have *some* one-letter neighbour — so the round-trip harness
   now scores every language twice, on all test rows and on those
   without a train neighbour. Usable test rows: Norwegian 27 → 123,
   Hungarian 0 → 805, Latvian 16 → 388. (An earlier suffix-only
   heuristic put this leakage at 0–5%; it missed substitutions and
   insertions, and those figures should not be quoted.) The v2
   round-trip baseline was measured on the old split and is not
   comparable; v2 must not be re-scored on the new one, since it trained
   on those rows. **Pipeline smoke-tested on this corpus (2026-11-27,
   CPU, ~10 min):** train 50 steps → export → evaluate all pass, and the
   harness loads the exported graphs. Facts that cost time to learn:

   - the exporter's quality gate cannot be passed by an undertrained
     model — a smoke needs `export_onnx.py --no-gate`;
   - `export_onnx.py` writes flat into `--out` (the published layout),
     so `eval_onnx.py --onnx <out>`, with no `/g2p`; it also takes a
     local model directory, not a Hugging Face repo id;
   - its two `optimum` strategies are inert under the pinned
     `transformers==5.23.0` (`AutoModelForVision2Seq` no longer
     exists); the manual `torch.onnx` path is the one that runs;
   - the manual export is faithful at the logit level (encoder hidden
     states within 1.4e-06 of PyTorch, decoder logits within 1e-04,
     identical top-2 ids), and the runtime's length-2 decoder bootstrap
     matches Hugging Face's real first step within 8e-05. Greedy text
     from an *untrained* model still diverges between the two — tie-
     flips on nearly flat logits — so never judge an export by text
     equality on an untrained model;
   - "missing keys in the checkpoint model loaded:
     `encoder.embed_tokens.weight`…" at the end of training is benign:
     all 172 tensors are present and none moved more than 0.006 from
     its base value;
   - the "missing keys" warning above and the untied input/output
     embeddings are both properties of the base `google/byt5-small`
     checkpoint, not of training (see "Tied embeddings: not a bug" in
     docs/byt5-training-evaluation.md).
   - batch 64 does not fit a 24 GB card for a whole epoch: the first
     full G2P run hit CUDA out-of-memory near step 20,000. Train with
     `--batch 32 --grad-accum 2` (same effective batch).
1. **kaikki for the remaining blocked locales** — done for uk/kor/vie/
   nep/lav (this PR). Finnish pulled and merged. Swedish-language
   wiktionary dump for swe enrichment (en.wiktionary is IPA-poor
   there).
   **2026-11-29: a pipeline for every other Wiktionary language**,
   `scripts/onboard_batch.py --from-ledger` (harvest with the stress marks
   kept, no fold, validate, benchmark; `audit/onboarded.json` records what
   each harvest found). Of the 25 living languages with at least 5,000
   Wiktionary entries, 17 yielded a lexicon and 8 carry almost no
   pronunciations (Norman: 157 of 11,614 entries, Ahtna: 3 of 5,719). The
   ledger's counts are senses; only a harvest shows how many have IPA.
   docs/coverage-ledger.md has both tables.
   Two further harvests on 2026-11-29 and 2026-11-30 took every other
   living language Wiktionary holds a dictionary of (70 more lexicons,
   among them Lao, Sinhala, Xhosa, Breton and Sorani) and then the
   historical, extinct and constructed ones (`--any-type`: 14 more,
   Latin with 72,783 words the largest). 101 languages are harvested in
   all; 197 carried too few pronunciations to use.
   scripts/register_onboarded.py registers them in build.py from the
   records.
   registers them in `build.py` from the records.
2. **Unihan kMandarin / kCantonese and CC-CEDICT** — done 2026-11-29.
   Readings converted into the lexicons' own notation with syllable
   tables learned from Wiktionary pairs, and measured against the
   lexicon before anything was written
   (`scripts/build_chinese_readings.py`, docs/chinese-readings.md).
   Unihan is under the Unicode License V3, CC-CEDICT under CC BY-SA 4.0,
   CC-Canto under CC BY-SA 3.0. It adds 24,245 characters and 103,253
   words to `cmn`, and 13,682 characters and 119,786 words to `yue`.
3. **Common Voice (CC0) + MFA forced alignment** — the classic route;
   now **two-track**:
   - *VoxCommunis track (done where covered)*: ~80 locales already
     aligned (CC0) — see the source table above. No lv grids exist.
   - *align-it-ourselves track (lv done 2026-11-20, et done 2026-12-24)*:
     CV 27.0 lv acquired from MDC (CC0, 6.34 GB, 199,667 validated
     clips); **full corpus** → `mfa align` (acoustic model trained on a
     15k-clip slice, G2P on the seed) → `scripts/harvest_voxcommunis.py`
     (min 2 attestations; plausibility guard) →
     `scripts/fold_latvian_cvfill.py` → **`lv` 1,704 → 42,919 entries**
     (fill 0.015% voice-drop, 100% agreement on 881 shared words,
     guesser exact 38.6% → **83.3%**). The fill's rows are machine-generated and
     the bundle's NOTICE says so. Epitran lav-Latn measured and
     rejected for the alignment dictionary (3% seed agreement, voicing
     errors); MFA's Phonetisaurus trained on the seed is the dictionary
     source, so OOV rows inherit seed conventions by construction.
     `et` ran on this recipe on 2026-12-24 (Common Voice Scripted Speech
     28.0 et, by `scripts/align_cv_locale.sh`): **`et` 2,747 → 35,546
     entries**, the dictionary's hit rate on Wikipedia text 18.4% → 63.8%,
     guesser exact 85.4% → 92.0% on held-out rows, which are mostly the
     fill's own, so that is self-consistency, not accuracy. `ga` follows
     on the same recipe. (MFA note: the PyPI
     wheel is unusable without conda-forge's `kalpy` —
     `conda create -n mfa -c conda-forge montreal-forced-aligner`.)
4. **MFA model-repo dictionaries — checked 2026-11-27; no arbiter for the
   weak locales.** The index is the GitHub Releases of
   `MontrealCorpusTools/mfa-models` (one release per model, tag
   `dictionary-<name>-v<ver>`; the release body carries maintainer, phone
   set, word count and license; human-readable mirror at
   mfa-models.readthedocs.io). `mfa model list` comes back empty on a
   fresh install because its unauthenticated GitHub API calls fail
   silently — read the releases API with a token instead. 143
   dictionaries; the suffix names the source: `_cv` is Vox Communis with
   an **Epitran** phone set (kazakh_cv, dutch_cv, …) — the same
   Epitran-derived material already parked under VoxCommunis, not an
   independent lexicon; `_mfa` is curated, **CC BY 4.0** (compatible with
   these bundles). Curated dictionaries overlapping ours: english
   (US/UK), german, french, russian, spanish, portuguese ×3, mandarin,
   korean, ukrainian, czech, polish, swedish, croatian, swahili. **None
   for kk, lb, sq, ne, lv, af, et, ga, lt or no.** Possible enrichment
   where a bundle is smaller than the MFA dictionary (swedish_mfa 49,655
   vs `sv` 22,766; croatian_mfa 61,060 vs `hr` 26,346 — but hr's only
   voice is a grapheme model): same harvest → seed-agreement → fold →
   audit pipeline as kaikki. Not a route to cleaning the thin locales.
   **`swedish_mfa` tried the same day and parked** (49,655 words, 37,858
   beyond our `sv` seed): after folding notation (tone letters → stress
   mark, dental diacritics and aspiration stripped, ʋ → v) the two
   dictionaries agree on 55% of the 11,797 shared words with stress
   ignored and 16.5% with it — a different transcription tradition, not
   stray symbols: retroflexes written `ɖ ʈ` where the seed has `r d`,
   `r t`; `ʂ` where the seed has `ɕ`; `'eː` against `'ɛ`; vowel length
   (`'ɪ`/`'iː`, `'a`/`'ɑː`); reduced unstressed vowels in the seed
   (`ʊ`) against full ones in MFA (`ɔ`). Only 40% of MFA entries carry a
   tone, so stress is absent from most of them while the seed marks it on
   every word. The kaikki fills that shipped agree with their seed at
   88–97%; this is in the parked VoxCommunis range (42–73%).
5. **Epitran (MIT)** — third voter for distillation next to ByT5
   small/tiny, and a fold reference for thin scrapes (kk, lt).
6. **UniMorph (CC BY-SA 4.0)** — inflection tables × our validated G2P
   = synthetic P2G training data at scale for the P2G-weak languages
   (isl 12%, hun 10%, swe, fin 10.4%).

## Per-locale gems (license check before use)

Lexique (fr), NST/Språkbanken (sv/no — check Nordic terms), EKI/Filosoft
(et), IPhOD/BEEP (en variants).

## Vocabulary scoping: where coverage actually hurts (2026-11-19)

`scripts/scope_vocabulary.py` measures each bundle's dictionary against
a ~30k-token Wikipedia sample per locale (cached under `runs-cv-scope/`,
gitignored) plus public Common Voice stats — the scoping step route #3
demanded before any alignment campaign. Reproduce with
`python3 scripts/scope_vocabulary.py` (add `--refresh` to resample).

- `tok_cov` — dictionary hit-rate on running text (the zero-risk tier).
- `est_eff` — plus the per-bundle guesser's holdout exact-match over
  the misses: `tok_cov + (1−tok_cov)·exact`. An **estimate**: holdout
  words are dictionary-like, runtime misses (names, inflections) are
  harder, so weak-guesser rows are optimistic.
- `cv_val_h` — CV *validated* hours (what MFA can align); `miss_typ` is
  an upper bound on general-text need, CV's sentence count bounds what
  alignment can add.

| lang | tok_cov | est_eff | dict | g2p | cv_val_h | cv sent |
|---|---|---|---|---|---|---|
| tn | — | — | — | — | 4.3 | 1,767 |
| kk | 13% | **40%** | 2,259 | 31% | 2.5 | 6,286 |
| lv | 12% | **46%** | 1,704 | 39% | **269** | 33,913 |
| lb | 38% | 69% | 3,797 | 51% | ~0 | 7 |
| no | 35% | 70% | 2,714 | 54% | 2.3 | 4,419 |
| ne | 14% | 75% | 2,135 | 71% | 1.4 | 1,321 |
| ga | 63% | 76% | 9,546 | 35% | 15 | 4,730 |
| sq | 24% | 82% | 4,866 | 76% | 9.1 | 50,009 |
| af | 47% | 85% | 2,073 | 71% | 1 | 4,826 |
| et | 17% | 88% | 2,747 | 85% | 63 | 10,874 |
| ku | 9% | 96% | 2,132 | 95% | 82 | 17,034 |
| de | 80% | 97% | 306,939 | 86% | 1,399 | 2.0M |
| hu | 55% | 98% | 67,835 | 96% | 139 | 326,553 |
| ka | 40% | 99% | 24,647 | 99% | 266 | 137,656 |

**Post-campaign state (2026-11-20, same Wikipedia samples re-scored):**
the table above records the pre-campaign scoping snapshot. Since then:
`lv` 1,704 → 42,919 entries — **tok_cov 12% → 67%, est_eff 46% → 94%**
(guesser 39% → 83.3%; the residual misses are English intrusions,
numerals, and a handful of function words); `ku` shipped at 2,559
(+ kaikki fill; est_eff 92% — the dictionary tier doubled but the
guesser's holdout now includes kaikki's harder inflected forms);
`tn` shipped at 1,974 (alignment-harvested; est_eff 97% on first
measurement). `et` 2,747 → 35,546 entries (CV 28.0 alignment fill,
2026-12-24) — **tok_cov 18% → 64%, est_eff 88% → 97%**. kk remains
the weakest locale (VoxCommunis parked; thin
audio). **kaikki fill (2026-11-26):** `no` 2,714 → 10,707 entries
(guesser 54.4% → 76.1%) and `af` 2,073 → 2,303 (71.2% → 76.4%) —
kaikki rows folded through each language's existing fold plus a
narrow-diacritic cleanup (`scripts/fold_kaikki_fill.py`): 88.9% /
97.1% agreement with the seed on shared words, 0.009% / 0.434%
voice-drop.

**Multi-word keys dropped (2026-12-25).** `scripts/merge_sources.py`
now drops every key with whitespace in it, from every source: a
consumer looks words up one token at a time, so such a key is never
reached. 29,940 rows in 12 dictionaries: `vi` 28,662 -> 6,627, `ka`
24,647 -> 22,010, `hu` 67,835 -> 66,254, `uk` 55,209 -> 53,971, `ko`
35,159 -> 34,098, `fin` 174,010 -> 173,498, `lt` 25,748 -> 25,432,
`lv` 42,882 -> 42,854, `isl` 15,807 -> 15,592, `kk` 2,259 -> 2,196,
`ku` 2,507 -> 2,291, `ne` 2,135 -> 2,097. `tok_cov` is unchanged
everywhere: a whitespace token never matched those rows. The `dict`
column above is the 2026-11-19 snapshot.

**`ga` campaign run, nothing taken (2026-12-25).** The same recipe on
the 13,266 validated clips of Common Voice Scripted Speech 28.0 ga-IE
(acoustic training 6 h 31 min, alignment 12 min) hears 2,873 words at
least twice, 1,266 of them new to the dictionary: with them the
dictionary would answer 98.0% of that corpus's words instead of
79.3%, and 71.6% of the Wikipedia sample instead of 65.5%. The rows
are not shipped. On dictionary rows it never saw, the same G2P is
exactly right 39.2% of the time against the bundle's guesser at 34.5%
on the same rows, 14.2% of its readings drop a phone (`chadhain` read
as `x nʲ`), and espeak-ng's Irish is no check (1.3% agreement with the
dictionary's own rows). What is missing is a G2P that reads unmutated
Irish spellings; the harvest is `runs-cv-scope/gle-new.tsv`
(untracked). With the rows in training the guesser scores 37.6% on
those held-out rows.

**What it settles.** Baselines validate the tiered architecture —
de/hu/ka sit at 98–99% effective despite 40–72% dictionary coverage,
because their guessers are strong; **across-the-board CV+MFA would buy
nothing there**. The archive's real exposure is concentrated:

1. **`lv` is the campaign jackpot** — worst effective coverage in the
   archive (46%) *and* 269 validated CV hours (33,913 sentences).
   Alignment there multiplies a 1,704-entry dictionary many times over.
2. **`kk` is the opposite pole** — equally weak (40%) but 2.5 h of
   audio: CV cannot save it. Route stays kaikki/Epitran/MFA-dict
   (routes #4/#5), as already ranked.
3. **`et` (63 h), `ga` (15 h), `ku`/kmr (82 h), `tn` (4.3 h, forced)**
   are the remaining viable alignment targets, in that order of
   expected gain-per-hour; ga's opaque orthography makes dictionary
   rows the only fix for its 35% guesser.
4. **Function-word fill — tried, measured, reverted.** The top misses at
   et/af/no are not long-tail words but `ja/oli/ka`, `op/om/na`,
   `etter/seg/eller`. Verified in the raw kaikki dump (2026-11-26):
   Wiktionary has **no IPA** for them (`men`, `da`, `også`: empty
   `sounds`; `eller`: audio only) — more scraping cannot fix this.
   `scripts/distill_missing.py` distills them with the archive's 2-vote
   rule, and its `--validate` measures that rule on held-out rows where
   the reference is known. On random held-out words the agreed outputs
   are **correct only 33–73% of the time — at or below the WFST guesser
   those words would otherwise reach** (no 33% vs 74%, af 59% vs 68%,
   sq 73% vs 76%, lb 55% vs 51%). Adding espeak-ng as an independent
   third voter helps (no 47%, af 68%, sq 77%) but still does not beat the
   guesser. An earlier commit shipped 151 af + 104 no rows on a two-vote
   rule plus inspection; that was reverted — the rows were model output
   of unproven accuracy on the most frequent words. **Success criterion
   for v3:** three-way precision must beat each locale's own guesser
   with margin, at n ≥ 100 held-out rows. Not reachable for `ku` (tag
   postdates the v2 corpus) or `et` (grapheme voice — no consumer).
   **Re-measured with the v3 models (2026-11-29)** on v3's own held-out
   rows: two-vote precision nep 100.0% (n = 21), afr 95.7% (n = 23), sqi
   90.3% (n = 72), nob 81.4% (n = 86), ltz 68.8% (n = 16), kaz 62.5% (n
   = 8). Every point estimate is above v2's 33–59% and the locale's
   guesser, but no locale reaches n ≥ 100, and these are dictionary rows
   where v2's were running-text words. It cannot be made like for like:
   the kaikki fills moved 246 of the 249 Afrikaans and 296 of the 299
   Norwegian CV words into v3's training split. `ku` and `tsn` are in v3
   now and could be distilled. Details: docs/byt5-training-evaluation.md
   ("The distillation gate"), `results/v3/distill-validate.json`.
5. `lb`/`no`/`ne` have almost no CV audio — cheap sources only
   (kaikki headroom, NST/Språkbanken for no).

Caveats: Wikipedia proxies runtime text, not CV's read-sentence
distribution; est_eff is optimistic where the guesser is weak; foreign
intrusions (English `the` in ga text) inflate miss counts slightly
(script purity per locale is in `audit/vocabulary-scoping.json`).

## Verifiers only — never ingest

MMS lexicons (**CC-BY-NC** — would contaminate the whole permissive
chain), espeak-ng/coqui lexicons inside voice archives (GPL chain — see
`docs/espeak-data-verification.md`), CELEX2 (no-redistribution).
