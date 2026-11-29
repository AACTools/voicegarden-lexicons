# Chinese readings: Unihan and CC-CEDICT

Mandarin (`staging/cmn`) and Cantonese (`staging/yue`) come from
Wiktionary, which pronounces 20,954 Mandarin and 17,307 Cantonese single
characters. Running text uses many more. On 2026-11-29 two open sources
were added to both lexicons as a fill, converted into each lexicon's own
notation by `scripts/build_chinese_readings.py`:

| lexicon | words before | words after | single characters before | after |
|---|---|---|---|---|
| Mandarin (`cmn`) | 147,316 | 274,813 | 20,954 | 45,223 |
| Cantonese (`yue`) | 106,238 | 119,920 | 17,307 | 30,989 |

They are only a fill: `scripts/merge_sources.py` adds them behind the
Wiktionary rows and never replaces one. The ByT5 models do not contain
them until the next corpus rebuild and retrain;
`docs/coverage-ledger.md` lists the gap. The figures on the readings are
written by that script into `audit/chinese-readings.json`.

## The sources

| source | what it gives | version used | licence |
|---|---|---|---|
| Unihan | kMandarin for 44,355 characters; kCantonese for 29,936 | 18.0.0, dated 2026-07-31 | Unicode License V3 |
| CC-CEDICT | Mandarin for 125,492 words, traditional and simplified | 125,492 entries, 2026-11-29 | CC BY-SA 4.0 |

The script pins each by the sha256 of the file the committed fill was
built from. Both addresses serve "latest", so a fetch that no longer
matches stops the build: new data means new rows in a published lexicon
and should be a decision. Each fill file has a `PROVENANCE.txt` and the
licence text beside it.

## How a reading becomes IPA

Neither source is IPA. `scripts/chinese_readings/zh2ipa.py` converts
pinyin and Jyutping with syllable tables that were not written by hand.
`learn_tables.py` derived them from (romanisation, IPA) pairs in
kaikki.org's extraction of the English Wiktionary, the lexicons' own
upstream, passing every IPA through this repository's normaliser and
Mandarin fold. A majority vote settles each syllable and the vote counts
stay in the tables: 179,523 aligned pinyin pairs gave 2,258
syllable-and-tone keys, 140,301 Jyutping pairs gave 2,336. Running the
two scripts on the dump reproduces all seven table files byte for byte.

What the converter adds is small, and its docstring states each piece:

- a third tone before a third tone is written 2, as the lexicon does;
- a neutral-tone syllable takes a lenited initial and a tone digit keyed
  to the syllable before it. These four rules rest on 3 to 9 pairs each;
  they are what the lexicon does with 的, 個, 吧, 子, but thinly attested;
- erhua and compound characters (瓲, kilowatt) are table entries.

A syllable the tables have never seen is rejected, never guessed. For
Unihan's reading of one character, a token with a single tone mark counts
as one syllable: 𥦷 'wòng', which is not a syllable, is dropped rather
than split into two.

No tone change is applied to 一 and 不, because the lexicon itself is
inconsistent. Before a fourth tone it writes 一 with tone 1 in 285 words,
tone 2 in 480, tone 3 in 131 and tone 4 in 588; before any other tone
the counts are 531, 339, 237 and 1,359. 不 before a fourth tone is tone 2
in 382 words and tone 4 in 227. There is no convention to match.

## How good the readings are

Measured against the lexicon on the words it already had:

| source | words compared | identical | same sounds, another tone |
|---|---|---|---|
| Unihan, Mandarin, single characters | 20,106 | 84.5% | 88.7% together |
| Unihan, Cantonese, single characters | 16,209 | 83.0% | 88.1% together |
| CC-CEDICT, Mandarin | 78,104 | 90.4% | 95.5% together |

The lexicon is both the comparison target and the source of the
notation, so these measure fidelity of conversion and choice of
reading, not whether a pronunciation is right. To tell those apart,
every differing reading was checked against the readings Wiktionary
itself lists for the word:

| | differs | a reading Wiktionary also lists | not in Wiktionary | lexicon row Wiktionary no longer lists |
|---|---|---|---|---|
| Unihan, Mandarin | 3,114 | 2,500 | 614 | 18 |
| Unihan, Cantonese | 2,761 | 1,074 | 1,687 | 640 |
| CC-CEDICT | 7,461 | 5,731 | 1,730 | 962 |

A reading Wiktionary also lists is a matter of choice between the
readings of a character or word that has several. That is four fifths of
the Mandarin differences. In the last column the lexicon's own row is
out of step with Wiktionary's current data, and the new source agrees
with Wiktionary today: an older scrape, not a new error.

**Cantonese is the weaker fill.** For 1,687 of the 16,209 characters the
lexicon had, Unihan's reading is one Wiktionary does not list. In a
sample these were other readings dictionaries give the character (a
literary reading against a colloquial one: 蝙 bin1 against bin2), not
slips. They have not been checked one by one. Unihan also records no
changed tones, which 3.9% of the Cantonese lexicon's rows carry.

**On the test split.** For the 209 Mandarin and 165 Cantonese single
characters of the current test split (`corpus/g2p.test.tsv`, seed 7),
Unihan's reading is the reference for 86.6% and 85.5%. That is a ceiling
for any system that reads characters systematically, whenever it is
scored against that split.

**Unihan or CC-CEDICT for a single character.** Both read 10,391 of the
lexicon's characters. Unihan's reading is the lexicon's for 81.0%, and
CC-CEDICT's first entry for 80.5%. Where the two differ (841
characters), Unihan's is the lexicon's in 44.1% against 37.3%. So a
single character takes Unihan's reading, and CC-CEDICT supplies one only
where Unihan has none.

## Rules for what goes in

- A word is Han characters, with a middle dot allowed between them (the
  lexicon has 主馬達·敖外魯月). 35 CC-CEDICT entries with digits or Latin
  letters are left out.
- A single character takes Unihan's reading. 24 characters that Unihan
  does not read take CC-CEDICT's.
- A word of which one spelling is already in the lexicon gets that
  reading for its other spelling too, so that 中国 and 中國 are pronounced
  alike. CC-CEDICT writes 一 and 不 with their citation tones where the
  lexicon applies the tone change. This holds only when the two have the
  same number of tones, the test for their being one word; 25 rows that
  share a spelling with a different word keep CC-CEDICT's reading.
- Where CC-CEDICT gives a word several readings, the first entry wins.
- Compatibility ideographs are written in their unified form, as the
  merge writes every word (NFC).

So the 103,253 CC-CEDICT rows are 41,903 the other spelling of a word
the lexicon has, 61,301 rows of 42,586 words new in both spellings, the
25 that share a spelling with another word, and those 24 characters.
967 entries do not convert (pinyin that is not plain syllables).

## Repairs to the existing lexicon

Six rows of the Mandarin scrape were broken, and had reached the
training corpus and the `zh` bundle: `clean_pron` in the corpus builder
rejects control characters, not letters, so `一` had been a phone token.
Five rows carried the character 一 where its syllable should be
(不一定, 不一會, 不一會兒, 不一樣, 不一致) and one had a syllable with no
sounds (𤑺蠡).

They are corrected in `staging/cmn/manual.tsv`, the repository's file
for curated corrections. For the five, 不 is written with tone 4 and 一
with tone 2: 一 before a fourth tone is second tone, 不 keeps its tone
before a non-fourth, and CC-CEDICT gives `bu4` in the three of them it
has. 不一致
also takes the lexicon's own spelling of zhì (`ʈ͡ʂ ʐ̩ 4`, as in 致); the
scrape's `ẑ` for it occurred in no other row. 𤑺蠡 is dropped: its first
syllable's sounds cannot be recovered. A manual row with no
pronunciation now drops a word.

The audit against the Piper zh_CN voice had been showing these all along:
on the old file its unmapped phones were `一` five times, `𤑺`, `ẑ` and
`ŋ̍`. It now runs on the merged lexicon, which is what the bundle ships,
and finds a 0.0004% drop: one word, 哼 `x ŋ̍`, left as it is for want of
a sourced reading.

## What it does to the per-language guesser

Each bundle trains a small WFST for words the dictionary lacks. Han
needs a low n-gram order for it, and the benchmark script now takes the
settings the bundle uses instead of the trainer's defaults, which read
5% of held-out Mandarin words at 4% exact. With order 3, on a
2,000-word holdout:

| | exact | sounds wrong (PER) | coverage | before the fill |
|---|---|---|---|---|
| Mandarin, 274,813 words | 55.2% | 9.2% | 84.0% | 53.8% exact at 13 MB |
| Cantonese, 119,920 words | 35.0% | 14.4% | 79.0% | 38.5% exact, 88.4% coverage at 11 MB |

The holdout is a sample: the same Mandarin lexicon scored 55.9% in the
bundle build. A point is noise; three and a half is not. For Cantonese
the fill is all rare single characters, which a WFST cannot read unless
it has seen the character, so the held-out words are harder now and
coverage falls. This benchmark cannot say whether the fill helped
Cantonese. It does say what the shipped guesser does on this lexicon.

## What it means for the next evaluation

- **Pronunciation to spelling gets harder for Chinese by construction.**
  A Mandarin single-character reading now has about 30 spellings (45,223
  characters over 1,528 readings; before, 20,954 over 1,458). In
  Cantonese 15 (30,989 over 2,056; before 8.7). Exact match will fall
  for a reason that is not the model. The scorecard needs the
  homophone-credited measure.
- **Report Chinese by source.** The fill files say which test words come
  from Unihan and CC-CEDICT; the rest come from Wiktionary. A single
  figure over both hides that systematic readings are easier to agree
  with than Wiktionary's.
- **Keep the v4 test words out of the next training data**, so that one
  split scores both models. Otherwise the comparison is contaminated:
  the corpus splits by word family drawn at random, and every new row
  reshuffles them.
- **Fix the family key for rare characters.** The corpus builder groups
  Han words by their first character only up to U+FAFF. A word beginning
  in Extension B or beyond gets a three-character key, so a single rare
  character and the words that begin with it can land in different
  splits. The fill adds about 20,000 such characters (15,996 in Mandarin,
4,036 in Cantonese).

## Rebuilding

    python3 scripts/build_chinese_readings.py             # fetch if needed, write the fill
    python3 scripts/build_chinese_readings.py --dry-run    # measure only
    python3 scripts/merge_sources.py cmn && python3 scripts/merge_sources.py yue

To relearn the tables from a new Wiktionary dump:

    python3 scripts/chinese_readings/extract_kaikki.py [DUMP.jsonl]
    python3 scripts/chinese_readings/learn_tables.py

The build measures against the lexicon as it stands without the fill
files, so running it again reproduces them exactly.

## The merge script

`merge_sources.py` was rewritten to hand the build that lexicon without
duplicating its precedence rules. It now prefers `wikipron.folded.tsv`
over `wikipron.tsv`, as it already preferred `kaikki.folded.tsv`, which
makes Mandarin's `merged.tsv` reproducible for the first time: no
script in the repository had produced it, and it was a copy of the
folded file. Run over all 188 staging
folders, the new script gives byte-identical output for 187; the 188th
is Mandarin, as intended.

That run also showed something unrelated to Chinese: the old script
reproduces the committed `merged.tsv` of 134 folders and not of 40,
among them German, Finnish, French, Italian, Korean, Swedish, Ukrainian
and Vietnamese. Those lexicons were made some other way. They are in git
and the corpus was built from them, but they cannot be regenerated from
their sources by the script in the repository.

## What is left

- No word-level Cantonese source, so Cantonese gains characters only,
  with no simplified spellings and no changed tones. A Cantonese
  counterpart to CC-CEDICT would allow the same spelling rule.
- 一 and 不 are left as each source writes them. Applying the tone change
  to the whole Mandarin lexicon would make it consistent; that is a
  decision about the lexicon, not the fill.
- A Unihan reading is one reading of a character. kHanyuPinyin, which
  lists several, was not used.
