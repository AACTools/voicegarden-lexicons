# Training the ByT5 multilingual G2P/P2G models

> **Note (2026-11-18):** the `scripts/train_byt5` / `scripts/fuzzy` code referenced below moved to the private [willwade/floravox-training](https://github.com/willwade/floravox-training) repo. This repo keeps the data pipeline.

## v2: Harmonized retrain (2026-08-30)

In August 2026 the models were retrained on a **harmonized 4.12M-pair
corpus** (+27% over v1's 3.02M), 142 language tags, with per-language
IPA conventions unified via a learned many-to-many EM aligner
(scripts/train_byt5/m2m_align.py (now in willwade/floravox-training, private)).

The retrain used the same architecture (byt5-small / tiny config) and
hyperparameters as v1, but with M2M-converted wikipron fill replacing
the raw union. The new models are published at:

- [G2P small](https://huggingface.co/willwade/byt5-g2p-multilingual)
- [G2P tiny](https://huggingface.co/willwade/byt5-g2p-multilingual-tiny)
- [P2G small](https://huggingface.co/willwade/byt5-p2g-multilingual)
- [P2G tiny](https://huggingface.co/willwade/byt5-p2g-multilingual-tiny)

Results on the same stratified 4000-row test set (v1 vs v2 on the
harmonized test split):

| model | v1 micro | v2 micro | Δ |
|---|---|---|---|
| g2p-small | 0.663 | **0.730** | +0.067 |
| g2p-tiny | 0.582 | **0.718** | +0.136 |
| p2g-small | 0.483 | 0.483 | 0.000 |
| p2g-tiny | 0.397 | 0.397 | 0.000 |

(The v1 scores on this test are lower than the published 0.731 because
the v1 test had mixed conventions, making tie-breaking easier. The v2
scores are on a harder, convention-clean test.)

Key per-language gains: spa +0.256, fra +0.222, por +0.570, nld +0.174.
Regression: deu -0.072, eng-UK -0.039. Detailed per-language diffs in
[floravox/results-h/](https://github.com/AACTools/floravox/tree/main/results-h).

Training run: RTX 3090, ~8h, ~$1.20 (small + tiny, both directions).

The English fine-tune experiment (below) is from v1 and remains
instructive despite the v2 corpus changes.

---

## v3: training run (2026-11-28/29)

**Naming.** In this file "v3" is only the label of the first run on the
word-family split (2026-11-28/29, 153 languages). It is not a published
name and will not be published: the public model repos already carry
commits titled "v3" from 2026-11-17, a different model for the tiny
sizes ("What the public model repos contain"). **v4 is the model to
publish**: the same recipe on the same split with Russian, Czech,
Catalan and Swahili added (157 languages; "Four published languages have
never been in the corpus"). It is measured the same way and compared
with this run's results.

Trained on the rebuilt corpus (153 languages, 4.36M training rows,
word-family split; see `docs/data-sources.md` item 0) on two rented
RTX 3090s (24 GB) with torch 2.15.0 / transformers 5.23.0, bf16. The
recipe is v2's — byt5-small for up to 3 epochs, effective batch 64,
early stopping after 4 validations without improvement, language-
balanced sampling — with one change forced by the hardware:

**Batch 64 does not fit a 24 GB card for a whole epoch.** The first G2P
run died of CUDA out-of-memory near step 20,000. Batches are not
length-sorted in transformers 5.x, and every so often 64 long sequences
land together and need more than the card has; a 150-step benchmark
never met one. `--batch 32 --grad-accum 2` keeps the effective batch at
64, uses 12–15 GB instead of 22–23 GB, and costs about 3% throughput.

| run | steps | epochs | wall | best validation exact |
|---|---|---|---|---|
| g2p small | 185,000 | 2.72 | 11h45m | 0.865 (step 165k) |
| g2p tiny | 190,000 | 2.79 | 3h06m | 0.807 (step 170k) |
| p2g small | 170,000 | 2.50 | 25h45m | 0.757 (step 150k) |
| p2g tiny | 170,000 | 2.50 | 4h03m | 0.686 (step 150k) |

All four stopped early, by design, a few thousand steps past their best
validation score. Speed on the 3090: G2P about 4.6 optimizer steps/s;
P2G 1.8 on average for small (its inputs are long IPA strings), 11.6
for tiny. P2G ran at batch 64 and survived, on 22.2 GB of 24 — too thin
a margin to rely on; `--batch 32 --grad-accum 2` is the default to reach
for on a 24 GB card. The whole run cost $11.55 of rented GPU time.

### Held-out accuracy

Each generation is scored **only on the split it never trained on** —
v3 on the word-family split (45,020 rows), v2 on the original
alphabetical-head split (41,948 rows; "v2" here is the public repos'
`model.safetensors` of 2026-08-31) — with the same code
(`floravox-training scripts/train_byt5/exact_g2p.py`: greedy decoding,
exact string match). Raw files in `results/v3/`.

| G2P | micro | macro | micro, leak-free | macro, leak-free |
|---|---|---|---|---|
| v2 small | 0.701 | 0.569 | 0.735 | 0.547 |
| **v3 small** | **0.856** | **0.743** | **0.848** | **0.705** |
| v2 tiny | 0.656 | 0.547 | 0.712 | 0.532 |
| **v3 tiny** | **0.808** | **0.695** | **0.804** | **0.645** |

"Leak-free" drops test words with an edit-distance-1 neighbour in that
split's training set (45% of v3's test rows, 36% of v2's).

Per language (small model; the 28 languages with ≥200 test rows in
both splits): v3 is better in 23, median gain **+12 points**.

- **Languages v2 could not do at all:** Vietnamese 0.0 → 98.2, Ancient
  Greek 3.0 → 97.1, Mandarin 0.0 → 77.0, Ukrainian 0.0 → 74.3,
  Cantonese 0.2 → 71.2, Dutch 11.3 → 60.4, Swedish 45.7 → 79.5.
- **Locales changed during the 2026-11 work:** Latvian 6.2 → 67.5
  (CV alignment fill), Norwegian 0.0 → 74.8 (kaikki fill and fold),
  Afrikaans 30.0 → 81.5; Kurdish (46.4) and Tswana (100.0, n = 17) are
  new languages v2 did not have.
- **Lower in v3:** Tagalog 93.7 → 88.3, Esperanto 99.8 → 98.4,
  Spanish (Latin America) 99.7 → 98.8, Spanish 98.0 → 97.7.

How much of the gap is the model and how much the test set cannot be
fully separated, because the two splits are different distributions:
v2's is short early-alphabet words, v3's is representative. The
leak-free columns narrow that but do not remove it. Two things are
safe to say: the v2 zeros are a property of v2's *data* — its training
rows and its test rows disagreed on conventions for those languages,
which is the contamination the v3 corpus builder removed — and the
v2 figures here (0.701 / 0.656 on the full old split) differ from the
v2 table above (0.730 / 0.718 on a stratified 4,000-row subset)
because the sample is different, not the model.

### Held-out accuracy — P2G

The same discipline: v3 on the word-family split (45,020 rows), v2 (the
2026-08-31 weights) on its own (41,948), one scorer (`exact_match.py`,
greedy, exact string match). Raw files in `results/v3/`.

| P2G | micro | macro | micro, leak-free | macro, leak-free |
|---|---|---|---|---|
| v2 small | 0.428 | 0.566 | 0.466 | 0.567 |
| **v3 small** | 0.758 | 0.753 | 0.798 | 0.734 |
| v2 tiny | 0.357 | 0.541 | 0.404 | 0.542 |
| **v3 tiny** | 0.697 | 0.697 | 0.726 | 0.660 |

For P2G the leak-free rows score *higher* than the rest, the reverse of
G2P: a test word with a close relative in training is the one a P2G model
confuses with that relative. The all-rows figure is the representative
one.

Per language (28 with ≥200 test rows in both splits): v3 is better in
25, median gain **+19 points** (tiny: 25/28, median +19). Languages v2
could not do at all — Finnish 0.0% → 97.0% (n = 1,599), Ukrainian 0.0% →
85.9% (n = 495), Vietnamese 0.0% → 78.9% (n = 389) — and the Spanish
varieties from 19–42 to 84–89; Dutch 16.0% → 63.0% (n = 646). The
locales of this round: Latvian 0.0% → 97.7% (n = 388), Norwegian 14.8% →
67.5% (n = 123), Afrikaans 35.0% → 77.8% (n = 27); Kurdish (75.4% (n =
69)) and Tswana (70.6% (n = 17)) are new. Lower: Old English 96.2% →
94.1% (n = 455), Italian 94.9% → 94.7% (n = 892), both at the ceiling.

**Exact match under-credits a P2G model whenever one pronunciation has
several correct spellings.** So every prediction was also judged against
the corpus's own lexicon, independently of our G2P
(`p2g_alternatives.py`): is the predicted spelling one that the lexicon
gives this same pronunciation? That separates the low scores that are an
artefact of the measure from those that are real.

| P2G, micro | exact | valid alternative | wrong pronunciation | not a word | exact + alternative |
|---|---|---|---|---|---|
| v2 small | 42.8% | 9.5% | 5.5% | 42.2% | **52.3%** |
| **v3 small** | 75.8% | 7.2% | 1.3% | 15.7% | **83.0%** |
| v2 tiny | 35.7% | 7.4% | 6.5% | 50.4% | **43.1%** |
| **v3 tiny** | 69.7% | 5.7% | 2.4% | 22.2% | **75.4%** |

- **Serbo-Croatian (`hbs`) "falls" from 99.6% to 55.1% and the model is
  fine.** The tag covers two scripts. Of its 293 misses, 287 are the
  same word in the other script (`пивар` → `pivar`). v2's test slice
  held 495 Latin-script words and no Cyrillic; v3's holds 452 Latin and
  201 Cyrillic.
- **The Sinitic languages are genuinely weak, and alternative spellings
  do not explain it.** For Mandarin, Cantonese, Min Nan and Wu, 65%–72%
  of predictions are not words of the language at all; alternatives add
  8%–30%, to 24–33%. "Do not ship" stands for the respeller there.
- **French is the homophone case**: alternatives add 19 points (42.4% →
  61.5%).
- **Greek, Ancient Greek and Thai (39%–47% "not a word") are real
  misses**: across all languages only 71 of 7,076 not-a-word predictions
  are a lexicon word once diacritics are ignored.

### Round trip: does a phoneme string survive the trip through a spelling?

This is the respeller's gate (definitions in "P2G round-trip baseline"
below): P2G, then G2P, on held-out rows. v3 on the new split, leak check
against the new train split; 21,163 rows, 153 languages, up to 500 per
language.

| | same word | verified homophone | **broken** | PER (misses) | respell in-charset |
|---|---|---|---|---|---|
| v2 small | 60.0% | 16.7% | **23.3%** | 14.1% | 99.2% |
| **v3 small** | 75.7% | 14.4% | **9.9%** | 7.4% | 99.6% |
| v2 tiny | 52.3% | 17.0% | **30.7%** | 16.1% | 98.9% |
| **v3 tiny** | 69.9% | 14.0% | **16.0%** | 9.7% | 99.1% |

Micro broken: 25.8% → 8.1% (small), 31.3% → 15.6% (tiny). By the tiers
used in the baseline (ship ≤ 5% broken, usable with care ≤ 15%, weak ≤
35%, do not ship above), languages per tier:

| tier | v2 small | **v3 small** | v2 tiny | **v3 tiny** |
|---|---|---|---|---|
| ship | 50 | **81** | 32 | **74** |
| usable with care | 36 | **35** | 35 | **28** |
| weak | 28 | **27** | 32 | **29** |
| do not ship | 36 | **10** | 51 | **22** |

Among the 46 languages with ≥100 rows in both splits, broken fell in 43
(small; median −5 points) and 40 (tiny; median −8). Largest: Ancient
Greek (`grc`) 0.8% from 86.4%, Persian (`fas`) 2.8% from 71.4%,
Cantonese (`yue`) 12.8% from 71.6%, Mandarin (`cmn`) 7.8% from 60.6%.
The rises are 1–3 points from near zero (Georgian 1 → 4%, Tagalog 3 →
4%, the Spanish varieties 0 → 1%). Still weak with ≥100 rows in v3
(small): Old Chinese (`och`) 68%, Literary Chinese (`ltc`) 42%, Min Nan
(`nan`) 36%, English (UK) (`eng-UK`) 28%, Dutch (`nld`) 26%, English
(`eng`) 23%. Full numbers:
`results/v3/p2g-roundtrip-v3-{small,tiny}.json`.

The baseline rows are the published ONNX of 2026-11-17: the same weights
as v2 for the small model, a different model for tiny ("What the public
model repos contain"). The 2026-08-31 tiny weights measure 30.5% broken
the same way, so the tiny baseline is the same for either model.

Two caveats. As with exact match, each generation is measured on its own
split, so part of the gap may be the rows. And the v3 numbers were
produced on a CUDA box in batches; its self-test passed with one near-tie
flip (top-two logits 0.0038 apart), so a few rows may decode differently
on another machine.

### The distillation gate, re-measured with the v3 models

Item 4 of `docs/data-sources.md`: distil missing function words only when
the small and tiny G2P models agree and, where espeak-ng has the
language, its segment skeleton agrees too. On v3's own held-out rows:

| locale | held-out rows | agreed | two-vote precision | 95% CI | three-way precision (n) | guesser on record |
|---|---|---|---|---|---|---|
| `nep` | 22 | 21 | 100.0% | 83–100% | 100.0% (21) | — |
| `afr` | 27 | 23 | 95.7% | 77–100% | 100.0% (19) | 68% |
| `sqi` | 79 | 72 | 90.3% | 81–96% | 88.0% (25) | 76% |
| `nob` | 123 | 86 | 81.4% | 72–89% | 89.7% (29) | 74% |
| `ltz` | 35 | 16 | 68.8% | 39–91% | 100.0% (3) | 51% |
| `kaz` | 18 | 8 | 62.5% | 17–100% | 62.5% (8) | — |

Every point estimate beats v2's 33–59% and the locale's guesser. None of
it clears the gate, for two reasons. **The samples are small**: the
largest three-way count is 29 against a requirement of 100. **And the
comparison with v2 is not like for like**: v2 was measured on Common
Voice running-text words, these are dictionary test rows. v3 cannot be
scored on the v2 rows — the kaikki fills put 246 of the 249 Afrikaans
and 296 of the 299 Norwegian words into v3's training split. That is
itself the result for those two locales: their common words now carry
dictionary pronunciations instead of falling through to the guesser.
What a distil run would still add: 84 Afrikaans rows covering 7.9% of
tokens in the sample, 50 Norwegian rows (4.2%). Raw file:
`results/v3/distill-validate.json`.

### Four published languages have never been in the corpus

Russian (545,315 entries), Czech, Catalan and Swahili are published as
bundles but have no rows in v2 or v3. Their staging folders hold only
`gruut.tsv`; `build_corpus.py` reads `staging/<lang>/merged.tsv` and
skips a folder silently when it is missing. 153 staging folders have
that file and the corpus has 153 tags. The other ten gruut-only folders
(German, French, Spanish, …) also have a kaikki-based folder that feeds
the corpus; these four have nothing else. The fix is small in code —
`merge_sources.py <lang> --strategy gruut-only`, a filter for gruut's
sense-numbered headwords (`а(2)`: 11,395 in Russian, 11,543 in Swahili),
the usual convention audit — and taking effect means a corpus rebuild and
a retrain.

**Staged 2026-11-29.** `scripts/stage_gruut_only.py` writes
`staging/rus/`, `staging/ces/`, `staging/cat/`, `staging/swa/` from
those gruut files, under three-letter tags like every other language and
without touching the folders the published bundles are built from. It
drops gruut's sense-numbered homograph variants (`а` and `а(2)`, `egypt`
and `egypt(2)`: every numbered headword also has a plain one, and a one-
answer-per-spelling model cannot use both) and headwords with digits or
symbols (`mp3 → m`, `d??ivoire`); the Catalan apostrophe and `·` are
orthography and stay. Kept: Russian 533,920 of 545,315; Czech 43,924 of
43,987; Catalan 8,631 of 8,633; Swahili 69,658 of 81,219. After that no
spelling has two pronunciations in any of the four. The corpus rebuilt
with the same seed: 157 languages, 5,105,454 entries; the 153 earlier
languages' splits are byte-identical to the first run's. That corpus is
what v4 trains on.

### What the public model repos contain

Found on 2026-11-29 while checking the logit scale below. The four
public repos (`willwade/byt5-{g2p,p2g}-multilingual[-tiny]`) hold two
generations side by side, and in the tiny pair they are not the same
model. By the Hub's last-commit dates and titles:

| file | last commit | small repos | tiny repos |
|---|---|---|---|
| `model.safetensors` | 2026-08-31, "harmonized retrain" | model A | model B |
| `pytorch_model.bin` | 2026-11-17, "v3: … clean corpus" | model A | model C |
| `config.json`, `generation_config.json`, `tokenizer_config.json` | 2026-11-17 | with the `.bin` | with the `.bin` |
| `added_tokens.json`, `special_tokens_map.json` | 2026-08-29 | — | — |
| `onnx/` (fp32), `onnx-int8/` | 2026-11-17, "v3 … ONNX" | model A | model C |

Established by comparing tensors, not inferred from commit messages:
the embedding matrix in each repo's ONNX against the one in its
`model.safetensors` and its `pytorch_model.bin`. In the small repos all
three are identical. In the tiny repos the ONNX and the `.bin` are
identical to each other and uncorrelated with the safetensors
(r = −0.013 for P2G, −0.006 for G2P): another training run. On 24
held-out P2G inputs the tiny repo's ONNX and its safetensors agree on 19
outputs, which is what two models trained on the same data do.

Consequences:

- `AutoModelForSeq2SeqLM.from_pretrained` prefers `model.safetensors`.
  Python users of the tiny repos get the 2026-08-31 weights with the
  2026-11-17 config and tokenizer files; ONNX users (sherpa-onnx, this
  harness) get the 2026-11-17 model. The small repos are consistent.
- The small repos still carry training leftovers (`optimizer.pt` 2.4 GB,
  a duplicate `.bin`, scheduler and RNG state).
- **The Hub's 2026-11-17 commit titles already call that model "v3".**
  See "Naming" at the top of the run section. Whatever is published goes
  up as one model per repo: weights in one format, the config and
  tokenizer that go with them, ONNX exported from those weights, nothing
  else.
- The language tags need no care: `<spa>` is tokenized byte by byte in
  every generation. The only added tokens are T5's unused
  `<extra_id_N>`.

So "v2" in this file means two different artefacts depending on the
measurement:

| measurement | small | tiny |
|---|---|---|
| G2P / P2G exact match, "v2" rows | 2026-08-31 weights | 2026-08-31 weights |
| round-trip baseline (2026-11-26), harness self-tests, the distiller's v2 figures | the published ONNX, = the 2026-08-31 weights | the published ONNX, = the **2026-11-17 model** |

The v2 tiny round-trip figure below (30.7% broken) is therefore the
2026-11-17 model's, not the 2026-08-31 weights'. The 2026-08-31 tiny
weights, exported and measured the same way for this check (19,099
rows): broken 30.5% macro, 30.8% micro, within a point of the 2026-11-17
model, so this run's tiny figure improves on both.
`results/v3/p2g-roundtrip-v2aug-tiny.json`.

### The tiny ONNX exports' logits are scaled

`export_onnx.py`'s manual variant applies the output head directly to the
decoder's last hidden state. For the tiny models, the model's own
`forward()` first multiplies that state by `d_model^-0.5` (T5 does this
when the config's `scale_decoder_outputs` is set, which is true for
byt5-tiny), so the tiny exports' logits are 16× the model's own. The
small models are not affected: their configs have
`scale_decoder_outputs: false`, and their exports agree with `forward()`
to 7e-06. Greedy and beam ranking are invariant to a positive scale, so
every measurement in this file stands, and so does every decode by the
harness, `eval_onnx.py` and sherpa-onnx; a probability read from the tiny
exports' logits is 16 times too sharp. The public tiny repos' ONNX (the
2026-11-17 model) carries the same scale: measured against its own
weights, its logits are 16.000 times its `forward()`'s. The exporter now
rescales, so future exports of either size match
`forward()`; the small graph is unchanged by that (the same 1,052 decoder
nodes), the tiny graph gains one multiplication. v3's files are the ones
that were evaluated, and whether to re-export the tiny pair before
publishing is a decision to take first, not a swap afterwards.

### Tied embeddings: not a bug

The smoke test left an open question: trained small checkpoints come
out with the input embeddings and the output head no longer tied,
although the config says tied. Resolved: **the base
`google/byt5-small` checkpoint already ships them as separate,
uncorrelated matrices** (correlation −0.01), and the small models
inherit that (v3: −0.04). The public repos' `config.json` (committed
2026-11-17) declares `tie_word_embeddings: false`. The tiny model is
built from a config that ties them, which is why it looked different.

### Housekeeping found along the way

- `corpus-v2split/g2p.train.tsv` was truncated on this machine (33,815
  of 4,307,596 rows). Restored from `p2g.train.tsv`, which holds the
  same rows with columns swapped; both are now 162,275,788 bytes.
- The published v2 small model repository carries training leftovers
  (`optimizer.pt` 2.4 GB, a duplicate `pytorch_model.bin`, scheduler and
  RNG state) that inference does not need. v3 should be published
  without them.
  - **The Hugging Face-format G2P weights were lost and rebuilt.** The
    first GPU box was destroyed after its ONNX exports and evaluation
    were downloaded, but before its `save_pretrained()` directories
    were. The manual export stores every parameter as an anonymous
    constant, so `floravox-training scripts/train_byt5/onnx_to_hf.py`
    rebuilds a checkpoint from it: it exports a reference model of the
    same shape filled with distinct random values, identifies each
    constant by value and carries the names over position by position,
    refusing unless the node sequences and constant shapes match, and
    verifies the result against onnxruntime before writing. The tool was
    tested on the two P2G exports, whose real checkpoints survive: both
    rebuilds are identical to them tensor for tensor (169 and 170
    tensors). The rebuilt G2P checkpoints agree with their exports to
    1e-07 (encoder states) and 6e-05 (logits). The rebuilt tiny
    checkpoint, scored on the whole held-out split from its directory on
    a CPU, reproduces the recorded result: the same exact rate in all
    153 languages, so the same verdict on every test row
    (`results/v3/g2p-tiny.rebuilt-check.json`).
  - **A smoke run overwrote a committed baseline twice.**
    `p2g_roundtrip.py` wrote to its default output path;
    `results/p2g-roundtrip-small.json` was restored from git each time
    and never pushed in that state. The harness now refuses to overwrite
    a results file without `--overwrite`.
  - **The harness's self-test is tie-aware.** It failed every CUDA run
    on one input (Danish `istanbul` decoded to `istabl` as a single
    sequence): measured, the top-two logits at that step are 0.0034
    apart. A disagreement now counts only if either path saw a margin
    above 0.05 at the step where the two part; every excused flip is
    printed.

---


## The English fine-tune experiment (2026-08-30): a negative result

Hypothesis: English scores lower than every comparable language
(fine-tuned small: 48% exact on the original holdout; German 94%)
because English was under-trained amid 3M competing pairs. A
concentrated fine-tune should lift it.

Setup: corpus-ft = eng-US (122k) + eng-UK (78k) + CMUDict-as-IPA
(only 2,266 genuinely new words, gruut already absorbed the rest)
plus a 300k replay sample from the other languages; 1 epoch, both
directions, both models fine-tuned from the published checkpoints on
an RTX 3090 (~40 min each).

Result: no improvement.

| model | published | fine-tuned |
|---|---|---|
| small | 52.1% | 52.9% (+0.8, noise) |
| tiny | 54.6% | 52.2% (-2.4, worse) |

The tiny's validation loss *rose* during training, the classic
degradation signature. The published checkpoints were kept.

What this tells us: English is not under-trained. The models already
fit the English data; held-out accuracy is bounded by the corpus's
internal inconsistencies (stress placement and vowel-reduction
conventions differ between the merged sources) and by English
orthography itself. Adding more of the same data cannot fix that.
The real lever, if English ever needs to improve, is corpus
convention cleanup: one source of truth for stress and reduction
rules, retrained from the cleaned data. That is a data-engineering
project, not a training run.

The corpus builder and CMUDict converter live in
`scripts/train_byt5/build_ft_corpus.py` and the floravox repo's
`floravox-g2p/examples/cmu2tsv.rs`, so the experiment is reproducible.

## 1. What was built

Four models (g2p/p2g × 300M/17M), trained on a 3.02M-pair corpus of
136 variety-keyed languages, published to HF with validated ONNX +
int8 variants:

| | micro exact | macro exact | TER |
|---|---|---|---|
| g2p-small | 0.731 | 0.636 | 0.140 |
| g2p-tiny | 0.729 | **0.654** | **0.139** |
| p2g-small | 0.533 | 0.582 | 0.467 |
| p2g-tiny | 0.495 | **0.614** | 0.505 |

## 2. Data audit

**Sources and licences** (verified during the work):
- WikiPron: CC BY-SA 4.0 (117 languages; dialect splits preserved:
  eng-US/UK, por-BR/PT, spa-ES/LatAm, cym N/S, hye E/W, ben Rarh/Dhaka,
  20+ Sinitic). Code Apache-2.0 but data follows Wiktionary terms.
- gruut lexicons: MIT (13 languages, stress-marked, voice-facing
  conventions — what piper-family voices consume).
- Weights released CC BY-SA 4.0 (conservative share-alike reading).
  **No closed-sourcing** — decided consciously.

**Data quality findings:**
- The gruut/WikiPron merge needs care: union-training halved German
  P2G (50%→16%) due to IPA convention conflicts. Fixed with merge
  strategies (gruut-only where gruut exists). Residual risk: the two
  sources still differ in symbol inventories *between* languages.
- WikiPron `filtered` vs unfiltered files per dialect — the filtered
  (dedup) ones are the right source; we take them.
- **The two silent-failure modes that cost the most**:
  1. Hand-written gate expectations were wrong twice (gruut spa uses
     ASCII "g", por uses IPA "ɡ"; por-BR "gato" ends in "o"). Fix:
     corpus-derived gates. Lesson: never hand-write test expectations
     when the corpus is the ground truth.
  2. The variety-merge tmux loop silently skipped 12 dialect dirs →
     v2 initially trained without eng/spa/por entirely (124 langs
     instead of 136), and cross-lingual transfer produced *plausible*
     garbage that passed casual inspection. Fix: corpus-tag guard
     before training. Lesson: cross-lingual transfer masks missing
     training data — verify tags, not outputs.

**Corpus stats**: 3.02M pairs, 136 tags, 1504 phone symbols, ~200MB.
Alphabetical split (no train/test leakage across near-duplicate
spellings). Junk filters drop <0.01%.

## 3. Training audit

**What worked:**
- byt5-small fine-tune: converged fast (early stop ~40% of budget),
  0.73 micro. Language-balanced √-frequency sampling lifted macro
  (tiny macro 0.654 vs the micro gap it implies).
- From-scratch tiny: **needs real warmup** (6% of steps). With ~10-step
  warmup it plateaued at byte-unigram entropy and produced
  language-tag echoes; with proper warmup it ties the 300M model
  (0.729 vs 0.731) at 1/18th size.
- group_by_length: ~30-40% step-time cut on short sequences.
- Early stopping saved ~60% of the smalls' GPU budget.

**What didn't / surprises:**
- p2g ceiling (~0.5-0.6 micro) is homophones, not model capacity —
  exact-match fundamentally understates P2G (Spanish b/v: 0.18 raw,
  near-zero TER). A homophone-credited scorer is written but not yet
  wired into the headline numbers.
- The small p2g (0.533) early-stopped possibly too eagerly vs tiny's
  10-epoch budget (0.495 micro but 0.614 macro). Different budgets
  confound the size comparison for p2g.
- English G2P (~0.70 in earlier runs on flatter splits) remains the
  weakest big language — deep orthography; the lexicon+WFST tiers
  carry it in deployment.

**Cost accounting:** ~$6 (first run, plus ~$4 lost to the broken-ONNX
redo) + ~$8 (corrected-corpus rerun + tiny retries) ≈ **$18 total GPU
for everything**, inside the $25 credit.

## 4. Inference audit (the optimization matrix)

Measured: fp32 / int8-dynamic / int8-static / fp16 × small/tiny,
single-thread CPU:

| | best variant | ms/word | size |
|---|---|---|---|
| small | int8 | 834 | 301 MB |
| **tiny** | **int8** | **77** | **18.5 MB** |

- int8: strict win (75% smaller, faster, no quality loss) — **but only
  after fixing torch.onnx constant-folding** (weights in Constant
  nodes are invisible to ORT quantization; convert to initializers).
- fp16 on CPU: 2-3× slower — rejected.
- KV-cache decoder export: designed, not yet built (linear-time decode
  is the next big lever after these).
- 77 ms/word for an 18.5 MB multilingual model = embeddable.

## 5. Usage audit

- Published artifact is consumable end-to-end: `hf download` +
  `onnx_reference.py` verified locally from a fresh pull.
- The conventions (byte+3, EOS, causal mask, length-2 bootstrap) cost
  days to discover; all encoded in the reference script. Any
  integration should start from it.
- Missing piece: the BCP-47 `langs.json` resolution table
  (user-facing `en-GB` → internal `eng-UK`) — data exists in the
  corpus tags; the floravox-side wiring is the remaining work.
- Sinitic varieties score 0 for G2P (logographic) — by design they
  need the dictionary tier; the model card says so.

## 6. Honest ledger of mistakes

1. Three "broken exports" were one broken harness (greedy decode
   prefix-reset) — v1 ONNX was probably fine; we destroyed the v1
   weights on a wrong diagnosis. The checkpoint-safety rule (never
   destroy until published) came from this.
2. The id=byte+3 convention took four sessions of debugging to find.
3. Hand-written gate expectations: wrong twice before being banned.
4. Silent variety-merge failure trained a model without English —
   caught only by corpus archaeology after publication claims.
5. 20-epoch tiny overcorrect (24h ETA) caught by watching the log.

Each has a structural fix now in the pipeline (corpus-derived gates,
tag guards, reference consumers, checkpoint retention).

## 7. Recommended next steps (ranked)

1. **Wire the tiny-int8 into floravox** as the default OOV tier
   (18.5 MB, 77 ms — fits the piper embeddability profile).
2. langs.json BCP-47 resolution + `from_voice()` in the Rust API.
3. Homophone-credited P2G scorer for honest headline numbers. More
   pressing since the Chinese readings were staged: a Mandarin
   single-character reading has about 30 spellings
   (docs/chinese-readings.md).
4. KV-cache decoder export (the remaining big speed lever).
5. Sinitic dictionary tier (graceful degradation for cmn/yue/...).
   Staged 2026-11-29: 24,245 characters and 103,253 words for `cmn`,
   13,682 characters and 119,786 words for `yue`
   (docs/chinese-readings.md). It is in the models with the next corpus
   rebuild and retrain. So are 101 other languages harvested from
   Wiktionary (docs/coverage-ledger.md), among them Latin with 72,783
   words.
7. Vietnamese tones in the corpus. The first run and v4 were trained on
   a `merged.tsv` that predates the correction of 2026-11-16: the level
   tone is written 7, espeak's clause-final variant, on 17,827
   syllables, where the bundle's file has 1. Their Vietnamese output
   gives every level-tone syllable a clause-final fall. It is fixed in
   staging for the next corpus rebuild; until then a decoder rule that
   replaces 7 with 1 for `vie` corrects it.
8. v4 is not released. It is measured, as the baseline for the
   word-family split. v4 lacks 101 languages and the Chinese readings,
   and carries the Vietnamese tone.
9. v5 is not released either. It was launched on 2026-11-30 at 00:42Z
   on the corpus after the harvests and the fixes above and cancelled
   the same morning, three and a half hours in, when the English
   lexicons were found to be the cause of English's scores
   (docs/english-accents.md): a quarter of the American rows were
   corrupt, more than half of both lexicons rested on pronunciations
   Wiktionary never labelled, and the British one had no stress mark.
   English was rebuilt by accent, `eng` giving way to `eng-US`, and the
   release is the next run: the same code on the corpus with those
   lexicons, v4's test words kept out of every accent's training rows,
   English reported by accent and by source.
10. v4, the baseline, finished on 2026-11-30. On the fixed test split
    of 50,848 rows: spelling to pronunciation 83.8% exact for the small
    model (83.1% leak-free) and 79.8% for the tiny; pronunciation to
    spelling 77.7% (81.0% leak-free) and 69.1%.
11. v6 is that next run, launched on 2026-11-30 from the corpus built
    after three faults in the English rebuild were fixed (every form of
    a word is tried, an optional schwa after an r is no American sign,
    England and Southern-England are British labels): 264 languages and
    5,621,851 rows. Its English is to be read with the frequency table
    in docs/english-accents.md: the British lexicon covers 78% of the
    20,000 most frequent words against the American lexicon's 97%, and
    what it lacks is mostly inflections and words Wiktionary records only
    in American pronunciation. The models fill those gaps at run time;
    how well is the first thing v6 is to be asked.
6. Consider byt5-base for the *small* slot only if English matters
   enough to chase the last points — else the tiny is the product.

## 8. Comparison to the field (final)

- CharsiuG2P: exists, MIT code, ~100 languages — but espeak-derived
  training data (GPL taint), no dialect splits, wrong output
  conventions for gruut-voices, no P2G. On our test through the same
  harness: 0.168 vs our 0.731 (conventions, not just quality).
- Bookbot P2G: English-only.
- Multilingual P2G at this scale with validated ONNX + int8 + dialect
  tags: nothing else we found. The claim "best open multilingual P2G"
  survives scrutiny on coverage + licence + artefact quality, with the
  homophone caveat noted.

## P2G round-trip baseline (v2 models, 2026-11-26)

> **Measured on the wrong artefact for tiny (found 2026-11-29).** These
> runs used the public repos' `onnx/` folders, committed 2026-11-17 as
> "v3". For the small model those are the v2 weights; for tiny they are a
> later, different model. Read "v2 tiny" below as "the 2026-11-17 tiny
> model". Details, and the 2026-08-31 tiny measurement: "v3: training
> run", "What the public model repos contain".

The respeller tier (rust-tts-wrapper #109: `<phoneme>` → a spelling an
orthographic engine can read) is gated on a measurement this archive
did not have: *does a phoneme string survive the trip through a
spelling?* `scripts/p2g_roundtrip.py` answers it per language on
held-out rows of the v2 test split (n = 500 per language, capped by
availability):

- **same word** — P2G returned the original spelling. A safe no-op: an
  engine pronounces it natively, whether or not our own G2P happens to
  transcribe it like the reference row.
- **verified homophone** — a *different* spelling that our G2P maps back
  to exactly the reference IPA. This is the respeller's value-add.
- **broken** — neither: the respeller changed the pronunciation. **This
  is the gate.**
- **respell in-charset** — the respelling uses only letters attested in
  that language's own spellings (whole train split). Guards against
  phoneme strings in disguise that only our G2P could read back.

Inference follows `onnx_reference.py`'s conventions with batching; a
`--selftest` proves the batched decoder against the single-sequence
reference before any number is reported (passes on CPU and CUDA). The
v2 test split is an **alphabetical head slice** per language, not a
random sample, so short early-alphabet words are over-represented, and
101 languages have fewer than 100 clean rows (†) — treat those as
indicative only. Hungarian has no clean held-out rows at all (its test
split is entirely suffix entries). Full numbers: `results/p2g-roundtrip-{small,tiny}.json`.

### Bundle languages, small model

| language | n | same word | verified homophone | **broken** | PER (misses) | respell in-charset | tier | tiny broken |
|---|---|---|---|---|---|---|---|---|
| Spanish (Latin America) (`spa-LatAm`) | 500 | 20% | 80% | **0%** | 0% | 100% | ship | 0% |
| Georgian (`kat`) | 170 | 83% | 16% | **1%** | 1% | 100% | ship | 4% |
| Spanish (`spa`) | 500 | 38% | 61% | **1%** | 0% | 100% | ship | 1% |
| Spanish (Spain) (`spa-ES`) | 500 | 43% | 56% | **2%** | 0% | 100% | ship | 0% |
| Portuguese (Portugal) (`por-PT`) | 500 | 62% | 36% | **2%** | 0% | 100% | ship | 4% |
| Italian (`ita`) | 500 | 95% | 3% | **3%** | 5% | 100% | ship | 3% |
| Basque (`eus`) | 119 | 15% | 82% | **3%** | 1% | 100% | ship | 6% |
| Albanian (`sqi`) | 48 † | 88% | 8% | **4%** | 7% | 100% | ship | 8% |
| Portuguese (Brazil) (`por-BR`) | 500 | 70% | 24% | **6%** | 2% | 100% | usable with care | 10% |
| Maltese (`mlt`) | 157 | 86% | 8% | **6%** | 3% | 100% | usable with care | 4% |
| Estonian (`est`) | 27 † | 93% | 0% | **7%** | 5% | 100% | usable with care | 0% |
| Gujarati (`guj`) | 40 † | 72% | 20% | **8%** | 10% | 100% | usable with care | 15% |
| French (`fra`) | 500 | 35% | 57% | **8%** | 2% | 100% | usable with care | 12% |
| German (`deu`) | 500 | 82% | 8% | **10%** | 7% | 100% | usable with care | 11% |
| Lithuanian (`lit`) | 197 | 77% | 13% | **11%** | 4% | 100% | usable with care | 16% |
| Vietnamese (`vie`) | 287 | 60% | 29% | **11%** | 3% | 100% | usable with care | 26% |
| Welsh (`cym`) | 145 | 71% | 16% | **13%** | 12% | 100% | usable with care | 12% |
| Kazakh (`kaz`) | 15 † | 73% | 13% | **13%** | 12% | 100% | usable with care | 27% |
| Ukrainian (`ukr`) | 257 | 83% | 3% | **14%** | 9% | 100% | usable with care | 19% |
| Nepali (`nep`) | 18 † | 56% | 28% | **17%** | 15% | 100% | weak | 22% |
| Latvian (`lav`) | 16 † | 69% | 6% | **25%** | 14% | 100% | weak | 38% |
| Luxembourgish (`ltz`) | 37 † | 57% | 16% | **27%** | 18% | 100% | weak | 81% |
| Swedish (`swe`) | 221 | 57% | 14% | **29%** | 17% | 100% | weak | 47% |
| Malayalam (`mal`) | 94 † | 59% | 12% | **30%** | 9% | 100% | weak | 26% |
| Norwegian Bokmål (`nob`) | 27 † | 67% | 0% | **33%** | 23% | 100% | weak | 78% |
| English (US) (`eng-US`) | 500 | 39% | 24% | **37%** | 14% | 100% | do not ship | 50% |
| Afrikaans (`afr`) | 20 † | 35% | 25% | **40%** | 7% | 100% | do not ship | 85% |
| Korean (`kor`) | 9 † | 0% | 56% | **44%** | 8% | 100% | do not ship | 67% |
| English (UK) (`eng-UK`) | 500 | 24% | 28% | **48%** | 17% | 100% | do not ship | 60% |
| Irish (`gle`) | 95 † | 36% | 13% | **52%** | 30% | 100% | do not ship | 53% |
| English (`eng`) | 500 | 31% | 17% | **52%** | 22% | 100% | do not ship | 68% |
| Mandarin (`cmn`) | 500 | 0% | 39% | **61%** | 33% | 100% | do not ship | 76% |
| Dutch (`nld`) | 500 | 18% | 20% | **61%** | 13% | 100% | do not ship | 60% |
| Persian (`fas`) | 500 | 7% | 22% | **71%** | 23% | 100% | do not ship | 93% |
| Cantonese (`yue`) | 500 | 0% | 28% | **72%** | 38% | 100% | do not ship | 88% |

All numbers in this section were measured on the corpus's original
test split, an alphabetical head slice per language. That split has
since been replaced by randomly assigned word families (the trade-off,
measured exactly, is in `docs/data-sources.md` item 0): v2 must not be
re-scored on the new split, because v2 trained on those rows, and the
harness now reports each language with and without test words that have
a one-letter neighbour in training.

Tiers: ship ≤ 5% broken, usable with care ≤ 15%, weak ≤ 35%, do not
ship above. Macro over all 150 languages with rows: 23.3% broken,
60.0% same word, 16.7% verified homophone (tiny: 30.7% broken).

### Rows the models have never seen

Rows added to the bundles after the v2 training run are held out by
construction, and they tell a different story from the test split —
the head slice flatters thin-training locales:

| post-v2 held-out rows | n | same word | verified homophone | **broken** | tiny broken |
|---|---|---|---|---|---|
| `lav` (CV-aligned fill) | 500 | 93% | 1% | **6%** | 23% |
| `afr` (kaikki fill) | 215 | 58% | 16% | **26%** | 44% |
| `nob` (kaikki fill) | 500 | 63% | 6% | **31%** | 36% |
| `kur` | 193 | 0% | 1% | **99%** | 96% |

### What this settles for #109

- **Shippable now, per language:** the Spanish and Portuguese varieties,
  Georgian, Italian, Basque (small model only — the tiny tier is
  roughly 1.5× worse everywhere and should not back the respeller).
  Note Italian "ships" almost entirely by returning the same word
  (95%): safe, but little value-add; Spanish and Basque are where the
  model genuinely respells (56–82% verified homophones).
- **Not shippable:** every English variety, Dutch, Persian, Mandarin,
  Cantonese, Irish — and the tiny model as a whole.
- **`kur` and `tn` have no P2G at all**: their language tags postdate
  the v2 corpus. They need the v3 training run.
- **`same word` hides convention noise in the v2 corpus**: Norwegian's
  test rows score 0% on raw IPA round-trip while the model returns the
  right word two times in three — the G2P transcribes it differently
  from the reference row (`a` vs `ɑ`), the duplicate-unfolded-
  conventions contamination the v3 corpus builder fixed. Gate on
  `broken`, not on raw IPA equality.

### Reproducing

CPU is ~0.65 rows/s for the small model (a 13-hour sweep); an RTX 3060
does ~40 rows/s (the whole table above in ten minutes, about $0.10 on
Vast.ai). On a `pytorch/pytorch:*-cuda12.4-cudnn9` image,
`onnxruntime-gpu==1.20.2` falls back to CPU **silently** unless cuDNN
is on the loader path — check `nvidia-smi`, and export
`LD_LIBRARY_PATH` over `site-packages/nvidia/*/lib`.

## Distillation precision (v2 models, 2026-11-26)

The expanded tier's rule — keep a model-generated pronunciation only
when the small and tiny G2P models agree — had never been measured
against references. `scripts/distill_missing.py --validate LANG=TSV`
does: on held-out rows with a known pronunciation, how often is an
agreed output actually right?

| language | held-out rows | small alone | 2-vote agreed | + espeak-ng as 3rd voter | WFST guesser |
|---|---|---|---|---|---|
| Norwegian Bokmål (`nob`) | 291 | 18.6% | 33.3% (24–44%) | 47.4% (23–72%, n=19) | 74% |
| Afrikaans (`afr`) | 234 | 39.3% | 58.7% (50–67%) | 68.3% (57–78%, n=79) | 68% |
| Albanian (`sqi`) | 48 | 64.6% | 72.5% (56–85%) | 77.3% (54–93%, n=22) | 76% |
| Luxembourgish (`ltz`) | 37 | 24.3% | 54.5% (19–88%) | 100% (48–100%, n=6) | 51% |
| Kazakh (`kaz`) | 15 | 53.3% | 70.0% (30–99%) | no espeak voice | 31% |
| Nepali (`nep`) | 18 | 83.3% | 86.7% (58–100%) | no espeak voice | 71% |

Two readings:

- **The agreement filter works as a filter**: agreed rows beat the
  single small model in every language (no 19% → 33%, af 39% → 59%,
  lb 24% → 55%). The espeak voter — an independent rule-based system,
  its notation mapped onto the seed's by a map learned from the seed —
  lifts it further.
- **It is still not good enough to write into a dictionary.** On random
  held-out words the best rows are correct 68–77% in af/sq, no better
  than the WFST guesser they would replace, and far below it for
  Norwegian. These locales had only 2–4k training rows in v2; the
  models are simply thin there. 2-vote rows were briefly shipped for
  af/no on inspection alone and reverted the same day.

**Gate for v3:** three-way precision must beat the locale's own guesser
with margin, measured on at least 100 held-out rows. Note the confound
in the Norwegian row: its reference transcriptions and the model's
output use different symbols for the same sounds (`a` vs `ɑ`), which
depresses "correct" — the label-noise problem the next section covers.

## Label noise in the dictionaries (2026-11-27)

Why is exact accuracy so low everywhere — for the models *and* for the
WFST guessers trained on the same data? Part of the answer is the
labels. A model-free test: in a phonemic language, words that share a
spelled ending should share a pronunciation. Grouping each dictionary's
words by their last three letters and scoring the last two phones
against the group's majority:

| dictionary | words | distinct phones | rime groups (≥5 words) | same ending → same pronunciation |
|---|---|---|---|---|
| Hungarian | 64,730 | 77 | 1,795 | **99.4%** |
| Finnish | 170,358 | 76 | 1,129 | **98.9%** |
| Estonian | 2,747 | 91 | 136 | 96.2% |
| Italian | 90,748 | 89 | 688 | 95.7% |
| German | 306,913 | 113 | 1,255 | 93.4% |
| Afrikaans | 2,276 | 64 | 115 | 94.4% |
| Latvian | 1,674 | 84 | 78 | 90.0% |
| Swedish | 22,598 | 83 | 771 | 89.9% |
| Albanian | 4,861 | 87 | 267 | **87.0%** |
| Dutch | 68,906 | 144 | 1,098 | 85.4% |
| Norwegian Bokmål | 9,875 | 102 | 302 | **84.7%** |
| Luxembourgish | 3,795 | 72 | 165 | **64.1%** |

The disagreements are systematic, not random — the same sound written
two ways: rhotics `ɹ`/`ɾ`/`r` (Albanian `-tor`: `ɔ ɹ` / `o ɾ` / `ɔ ɾ`),
gemination as `k` or `kː` (Norwegian `-ikk`: `ɪ k` / `ɪ kː` / `i k`),
vowel pairs `ɪ`/`i`, `o`/`ɔ`, `ʊ`/`u`, `ə`/`ɛ`, and Afrikaans `a`/`ɑ`
(`arm → ɑ r m` beside `ander → a n d ə r`). Some is genuine linguistic
variation; much is transcriber notation. A Norwegian probe: 12.5% of
double-letter words carry no geminate mark (`abbedissen → ɑ b e d ɪ s n̩`),
yet the same set holds true exceptions (`abbé`, `aberrant`); 1.4% of
entries contradict a ≥90%-unanimous rime majority, and espeak-ng sides
with the majority against the entry in 81 of those 135 cases.

Consequences:

- every exact-match number in this archive is a floor, including the
  published guesser holdout rates (a guesser cannot learn a rule the
  labels do not follow);
- the round-trip gate above undercounts correct rows where the model's
  symbol differs from the reference's;
- most importantly for TTS, **the voice receives different phoneme
  symbols for the same sound depending on which entry it came from**.
  These voices were trained on espeak-ng's phonemes; today the seed
  dictionaries agree with espeak's output (skeleton, notation mapped
  from the seed) only 17–41% of the time.

Cleaning is possible but is not a regular expression: it needs
orthographic laws per language (double letters are geminates in
Norwegian — except in loans), within-dictionary majority consensus, and
an independent arbiter for every candidate fix (espeak-ng, which is
what the voices expect anyway). It should precede the v3 training run:
v3's builder deduplicated symbols across languages, but within-language
synonymy of this kind survives that.

**What shipped from this investigation (2026-11-27):** only the rewrites
that are justified by the language rather than by a model, and only for
Norwegian Bokmål, where it was measured end to end. Rhotic spellings
(`ɾ ʁ ɹ ɽ`) become `r` (one rhotic phoneme; 454 positions) and
aspiration marks are stripped (broad inventory; 87 positions), in
`scripts/fold_norwegian.py`. Guesser holdout exact 76.1% → 77.1%, PER
9.1% → 8.4%, rime consistency 85.0% → 85.7%, voice-inventory drop
unchanged. Not shipped, deliberately:

- **gemination fixes** — guards trade one error for another (a stress
  guard protects `offisiøs` but wrongly blocks `forestilling`);
- **a broad espeak-anchored rewrite** — lifts the guesser to 80.8% only
  by copying espeak's mistakes into correct entries (`abakus`,
  `abandonen`, `abattoir`);
- **`v`/`ʋ`** — espeak emits `v`, the seed's majority is `ʋ`, and which
  the voice prefers is unknown;
- **the same merge in other languages** — Spanish, Portuguese and
  Albanian contrast a tap `ɾ` with a trill `r`.

Two candidate arbiters were tried for the rest and failed: Azure's
pronunciation assessment returns phoneme labels for en-US only (empty
for every other locale tested, including en-GB), and MFA's published
dictionaries have none for the weak locales (`swedish_mfa`, the one
sizable overlap, agrees with our seed on 55% of shared words).
No key is, or was ever, in this repository. One lives in a file under
`~/.config`, outside every repository, and reaches a shell as
`MICROSOFT_TOKEN` and `MICROSOFT_REGION`; `.env` files are ignored here.
