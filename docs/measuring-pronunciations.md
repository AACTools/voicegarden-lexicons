# Measuring pronunciations

How to tell whether a pronunciation is right, and how to compare two
systems fairly.

## The problem with exact string match

Exact string match between an IPA reference and a prediction conflates
two different things: the prediction has different *sounds*, or it
writes the same sounds differently. That matters twice over. It
understates our models (a "miss" may be `ɪ` where the reference wrote
`i`), and it makes every comparison with another system a comparison of
notation.

The repository already holds the evidence. For nine languages a second
source's pronunciation of the same word is kept (`staging/*/variants.tsv`).
Scoring primary against variant, 401,100 words:

| language | words | same string | segments identical | segments within one feature | stress differs |
|---|---|---|---|---|---|
| Spanish (`spa`) | 81,766 | 48.4% | 97.0% | 97.4% | 0.0% |
| English (`eng`) | 79,306 | 3.9% | 95.5% | 96.4% | 20.6% |
| French (`fra`) | 61,139 | 95.8% | 99.5% | 99.9% | 0.0% |
| Portuguese (`por`) | 56,813 | 6.5% | 79.6% | 82.5% | 0.0% |
| German (`deu`) | 47,002 | 17.3% | 90.4% | 93.9% | 0.0% |
| Dutch (`nld`) | 32,702 | 100.0% | 100.0% | 100.0% | 0.0% |
| Italian (`ita`) | 28,730 | 100.0% | 100.0% | 100.0% | 0.0% |
| Persian (`fas`) | 9,266 | 1.7% | 60.4% | 90.3% | 0.0% |
| Swedish (`swe`) | 4,376 | 14.5% | 95.9% | 97.8% | 0.0% |

Two sources of ours agree on the exact string for 44% of these words and
on 94% of 3.3 million aligned sounds. Persian is the extreme: the strings
almost never match and nine tenths of the sounds are within a feature of
each other. Portuguese and Persian do differ in a fifth to two fifths of
segments, and English's two sources disagree on where stress falls in a
fifth of syllables: those are real differences, not notation.

## The scorer

`scripts/phone_distance.py` aligns two pronunciations segment by segment.

- A substitution costs the share of articulatory features that differ
  between the two segments (PanPhon's feature table: `ɪ`/`i` differ in
  one feature, `t`/`k` in several). An insertion or a deletion costs 1.
- Length, stress and tone are scored separately and never added to the
  segment cost: a tone language should not be told its tones are wrong
  only because a source omits tone marks.
- Three spellings of one affricate (`t͡ʃ`, `t ʃ`, `ʧ`) are the same two
  segments; ASCII `g` is `ɡ`.
- A symbol the table does not know stays as an unknown segment and costs
  like a mismatch. It is never dropped.

Coverage on the training corpus: of 44.6 million phone occurrences,
96.5% resolve to one known segment and 1.0% to several; the only unknowns
are tone marks (0.6%), which are handled as tone.

    python3 scripts/phone_distance.py --selftest         # 15 known pairs
    python3 scripts/phone_distance.py DUMP.tsv OUT.json  # <lang>\t<word>\t<ref>\t<pred>
    python3 scripts/phone_distance.py --pair "n ɪ˧˥ x a ʊ˥˩" "n i˧˥ ɕ j a ʊ˥˩"

It depends on `panphon` (`pip install panphon`).

## What a fair comparison needs

Three layers, all on the same held-out words, reported per language.

1. **Sound, not string.** The scorer above on every system's output.
   Systems with different notation become comparable.
2. **A reference that is not the training data.** Pronunciations from
   another source than the one the model learned from. The forced
   alignments of Common Voice (VoxCommunis, CC0, about 80 locales) are the
   candidate; note that an alignment is driven by a dictionary, so they
   are independent of *our* dictionaries rather than of dictionaries in
   general.
3. **End to end.** Synthesise each held-out word with a real voice from
   the dictionary, from the model and from a baseline; transcribe with
   Whisper; see whether the word comes back. This is the only measure
   that reflects what a listener hears, and it needs an audited voice
   (30 languages today).

Baselines: espeak-ng, Epitran, CharsiuG2P, the per-language guessers, a
large-language model, and our own earlier versions. Result: a
per-language scorecard with a stated threshold for trusting the model,
which becomes the rule for when to fall back to the dictionary or the
guesser.

The only comparison on record so far is against CharsiuG2P through the
same harness (0.168 against 0.731 exact), and it is mostly a comparison of
output conventions. "Better than other systems" is not yet shown.
