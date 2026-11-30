# Chinese readings: Unihan and CC-CEDICT

Mandarin (`staging/cmn`) and Cantonese (`staging/yue`) come from
Wiktionary, which pronounces 20,954 Mandarin and 17,307 Cantonese single
characters. Running text uses many more. On 2026-11-29 three open sources
were added to the two lexicons as a fill, converted into each lexicon's
own notation by `scripts/build_chinese_readings.py`: Unihan's readings
for single characters, CC-CEDICT's Mandarin words and CC-Canto's
Cantonese words.

| lexicon | words before | words after | single characters before | after |
|---|---|---|---|---|
| Mandarin (`cmn`) | 147,316 | 274,813 | 20,954 | 45,223 |
| Cantonese (`yue`) | 106,238 | 239,706 | 17,307 | 30,996 |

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
| CC-Canto | Cantonese for 105,862 CC-CEDICT words and 34,335 of its own | 2015-09-23 and 2017-02-02 | CC BY-SA 3.0 |

The script pins each by the sha256 of the file the committed fill was
built from. Both addresses serve "latest", so a fetch that no longer
matches stops the build: new data means new rows in a published lexicon
and should be a decision. Each fill file has a `PROVENANCE.txt` and the
licence text beside it. words.hk, the community Cantonese dictionary, is
not used: its data is under a non-commercial licence.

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

一 and 不 take their spoken tones in words: 一 is second tone before a
fourth tone and fourth tone before any other, and 不 is second tone
before a fourth tone. In a number or a date 一 keeps its own tone
(一月, 第十一). CC-CEDICT writes citation tones. The lexicon already
holds the spoken form for the third-tone change everywhere, and follows
the same rule for these two, with exceptions:

| | as the rule says | otherwise |
|---|---|---|
| 不 before a fourth tone | 325 | 44 |
| 不 before another tone | 1,232 | 11 |
| 一 before a fourth tone | 272 | 90 |
| 一 before another tone | 493 | 128 |

Most of the exceptions are real: dates and ordinals, or a 一 that
belongs to the word before it (統一性, 唯一性). Some are Wiktionary's
slips in very common words (不是, 一次, 一下, 一共). Those are left as
they are: a rule cannot tell them from the real exceptions, so
rewriting the lexicon would do more harm than good.

Applied to CC-CEDICT's readings, the rule makes 803 more words agree
with the lexicon and 78 disagree, so the fill uses it. It changes the
reading of 887 of the fill's rows.

## How good the readings are

Measured against the lexicon on the words it already had:

| source | words compared | identical | same sounds, another tone |
|---|---|---|---|
| Unihan, Mandarin, single characters | 20,106 | 84.5% | 88.7% together |
| Unihan, Cantonese, single characters | 16,209 | 83.0% | 88.1% together |
| CC-CEDICT, Mandarin | 78,104 | 91.4% | 95.5% together |
| CC-Canto, Cantonese | 69,626 | 91.9% | 97.5% together |

The lexicon is both the comparison target and the source of the
notation, so these measure fidelity of conversion and choice of
reading, not whether a pronunciation is right. To tell those apart,
every differing reading was checked against the readings Wiktionary
itself lists for the word:

| | differs | a reading Wiktionary also lists | not in Wiktionary | lexicon row Wiktionary no longer lists |
|---|---|---|---|---|
| Unihan, Mandarin | 3,114 | 2,500 | 614 | 18 |
| Unihan, Cantonese | 2,761 | 1,074 | 1,687 | 640 |
| CC-CEDICT | 6,736 | 5,156 | 1,580 | 431 |
| CC-Canto | 5,649 | 577 | 5,072 | 428 |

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

**Cantonese words are better than Cantonese characters.** CC-Canto's
word-level readings match the lexicon on 91.9% of the words both have,
where Unihan's characters match 83.0%. They carry no changed tones,
which 3.9% of the Wiktionary rows have, and they date from 2015.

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
  alike. This holds only when the two have the same number of tones, the
  test for their being one word; 25 rows that
  share a spelling with a different word keep CC-CEDICT's reading.
- Where CC-CEDICT gives a word several readings, the first entry wins.
- Compatibility ideographs are written in their unified form, as the
  merge writes every word (NFC).

So the 103,253 CC-CEDICT rows are 41,903 the other spelling of a word
the lexicon has, 61,301 rows of 42,586 words new in both spellings, the
25 that share a spelling with another word, and those 24 characters.
967 entries do not convert (pinyin that is not plain syllables).

The 119,786 CC-Canto rows are 38,498 the other spelling of a word the
lexicon has, 81,274 rows of 57,794 words new in both spellings, 7 that
share a spelling with another word, and 7 characters Unihan does not
read. 163 entries are not Han words and 831 do not convert (Latin
letters, or alternative readings side by side).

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

Twenty-five rows of the Cantonese scrape were broken in the same way.
Sixteen held two alternative readings in one row, so that the word was
said twice (丫臣 *aa1 san4*, then *aa1 san3*): they keep the first. Six
had lost syllables (一陣 had none of its first) and three were garbled.
Those take the complete reading from CC-Canto where it has the word,
and otherwise the missing characters from Unihan, keeping Wiktionary's
own syllables where they were right: in 藏曆新年 Wiktionary has 藏 as
*zong6*, which is correct, where Unihan's default is *cong4*. All are
in `staging/yue/manual.tsv`, each with one syllable per character.

## What it does to the per-language guesser

Each bundle trains a small WFST for words the dictionary lacks. Han
needs a low n-gram order for it, and the benchmark script now takes the
settings the bundle uses instead of the trainer's defaults, which read
5% of held-out Mandarin words at 4% exact. With order 3, on a
2,000-word holdout:

| | exact | sounds wrong (PER) | coverage | before the fill |
|---|---|---|---|---|
| Mandarin, 274,813 words | 55.2% | 9.2% | 84.0% | 53.8% exact at 13 MB |
| Cantonese, 239,706 words | 46.3% | 13.3% | 89.3% | 38.5% exact, 88.4% coverage at 11 MB |

The holdout is a sample: the same Mandarin lexicon scored 55.9% in the
bundle build, and the same Cantonese lexicon 46.2%. A point is noise.
For Mandarin the difference from before is within it. For Cantonese it
is not. With Unihan's characters alone the guesser read 35.0% of
held-out words at 79.0% coverage, below where it had started, because a
WFST cannot read a character it has not seen. With CC-Canto's words it
reaches 46.3% at 89.3%. So the word-level fill helped the shipped
guesser where the character fill alone had not.

## What it means for the next evaluation

- **Pronunciation to spelling gets harder for Chinese by construction.**
  A Mandarin single-character reading now has about 30 spellings (45,223
  characters over 1,528 readings; before, 20,954 over 1,458). In
  Cantonese 15 (30,996 over 2,057; before 8.7). Exact match will fall
  for a reason that is not the model. The scorecard needs the
  homophone-credited measure.
- **Tones must be taken as the user gives them.** In the lexicon 你好
  is *ni2 hao3* and 不是 is *bu2 shi4*: the tones that are spoken.
  Someone offering sounds to an AAC system gives dictionary tones, *ni3
  hao3*, *bu4 shi4*. The lookup that turns a user's phonemes into
  candidate words has to accept the dictionary tone where the lexicon
  holds the spoken one. That need already exists, because of the
  third-tone change; 一 and 不 add to it.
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

## The merge script, and where every lexicon comes from

`merge_sources.py` was rewritten to hand the build that lexicon without
duplicating its precedence rules. It now prefers `wikipron.folded.tsv`
over `wikipron.tsv`, as it already preferred `kaikki.folded.tsv`, which
makes Mandarin's `merged.tsv` reproducible: no script in the repository
had produced it, and it was a copy of the folded file. It also reads
`voxcommunis.folded.tsv`, which is Tswana's lexicon whole. Run over all
188 staging folders, the rewritten script gives byte-identical output
for 187; the 188th is Mandarin, as intended.

Running it everywhere showed that the merge is not the last step for
every language, and that nothing recorded which were which. About half
the fold scripts rewrite `merged.tsv` in place after the merge, four
lexicons are staged from gruut by another script, eight hold a WikiPron
fill cleaned by a pass that is not kept, and twelve were brought back
from a rented box as finished files. The consequence was not
theoretical. The level tone of Vietnamese was corrected on 2026-11-16
in the file the bundle is built from, and not in the file the corpus is
built from, so the first run and v4 were trained with 17,827 syllables
marked as the clause-final falling variant of a level tone. That is put
right in staging, and the `vi` bundle now reads the merged file, as
every other bundle does.

`scripts/audit_lexicon_recipes.py` records the recipe of each lexicon
and proves it, by running it in a scratch copy and comparing byte for
byte (`audit/lexicon-recipes.json`). It is not in CI; run it when a
source or a fold changes.

The first run found 25 lexicons that did not reproduce. They were made
reproducible on 2026-11-30:

- **Twelve variety folders** (spa-ES, por-PT, eng-US, eng-UK, cym-North
  and the rest) had been brought back from a rented box as finished
  files. Eight were scraped again from WikiPron and came out identical.
  eng-UK was WikiPron's British file, merged without the kaikki.tsv that
  was placed beside it and never merged in, and eng-US a copy of the
  gruut English lexicon; both were rebuilt on 2026-11-30 from
  Wiktionary's accent-labelled IPA (docs/english-accents.md). spa-ES and
  por-PT cannot be remade: WikiPron has
  withdrawn the files they came from and now lists a smaller Castilian
  Spanish (137,542 entries against the 595,857 words here). They stand
  as they are, and the record says why.
- **Eight lexicons** (German, English, Persian, French, Italian, Dutch,
  Portuguese, Spanish) were gruut plus a WikiPron fill converted into
  gruut's notation by a pass that was not kept. A plain token map learned
  from the rows reproduces 99.97% to 100% of the fill for five of them
  and 72% and 95% for Portuguese and English, so the map alone would not
  do. The converted fill is written out beside each as
  `wikipron.in-gruut.tsv`, which the merge places behind gruut; Dutch
  also needed `gruut.folded.tsv`, because the same pass changed its own
  rows and dropped 172 of them. Swedish is the same case with a
  Wiktionary fill. English's fill did not survive the next day's look: a
  quarter of its rows were corrupt, and English was rebuilt by accent
  without it (docs/english-accents.md).
- **Afrikaans, Norwegian Bokmål, Kurdish and Latvian** had capitalised
  headwords (Aarde, 2D, Pakistan) from a harvest that kept capitals, and
  the merge lowercases Latin-script keys as it does for every language.
  They are regenerated from their current sources, with the rows no
  source yields kept in `kept.tsv`: every word is still there in some
  case, a few words from the newer harvest came in (4, 703, 7 and 15),
  and seven Norwegian readings follow the current source.

Of 265 lexicons, 263 now reproduce byte for byte (the ten English ones, rebuilt
on 2026-11-30, each from kaikki's English dump: docs/english-accents.md). The two that do not
are spa-ES and por-PT.

## What is left

- CC-Canto writes no changed tones, and its readings date from 2015. A
  current Cantonese dictionary under a licence that allows
  redistribution would do better; words.hk, the obvious one, does not
  have one.
- Wiktionary's slips for 一 and 不 in some very common words (不是, 一次,
  一下, 一共) remain in the lexicon. A short curated list in
  `staging/cmn/manual.tsv` would put them right for TTS.
- A Unihan reading is one reading of a character. kHanyuPinyin, which
  lists several, was not used.
