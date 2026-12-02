# English by accent

*Rebuilt 2026-11-30 by `scripts/build_english_accents.py`. Nothing is
published from it yet: the models that train on these lexicons are the
next run, and they are measured before anything is released.*

English had one regionless lexicon and two "varieties", and it scored
worst of every language in the first evaluations (37–48% of round trips
broken, every variety "do not ship"). The lexicons were the cause. There
is now one lexicon per accent, each from the pronunciations Wiktionary
labels for that accent, in one notation, with stress.

## What there is now

| tag | accent | words | with a stress mark | symbols | where the rows come from |
|---|---|---|---|---|---|
| `eng-US` | General American | 163,668 | 99.5% | 41 | gruut 124,384; Wiktionary's US-labelled IPA 17,275; unlabelled American 21,311; 698 without a mark |
| `eng-UK` | British (RP) | 79,749 | 98.9% | 44 | UK-labelled IPA 37,164; unlabelled British 41,518; stress carried over from the American row 214; old WikiPron rows 720; 819 without a mark |
| `eng-AU` | Australian | 5,507 | 98.6% | 71 | Wiktionary's Australia-labelled IPA |
| `eng-NZ` | New Zealand | 3,776 | 97.6% | 71 | New Zealand-labelled IPA |
| `eng-CA` | Canadian | 4,791 | 98.8% | 60 | Canada-labelled IPA |
| `eng-Scotland` | Scottish | 2,543 | 98.0% | 54 | Scotland-labelled IPA |
| `eng-IN` | Indian | 623 | 87.2% | 68 | India-labelled IPA |
| `eng-IE` | Irish | 356 | 98.9% | 56 | Ireland-labelled IPA |
| `eng-SG` | Singaporean | 221 | 94.1% | 48 | Singapore-labelled IPA |
| `eng-ZA` | South African | 108 | 97.2% | 44 | South Africa-labelled IPA |

Each folder's `english-accents.json` holds these counts for the dump it
was built from. The bundles are `en` (US), `en-GB`, `en-AU`, `en-NZ`,
`en-CA`, `en-Scotland`, `en-IN`, `en-IE`, `en-SG` and `en-ZA`; the tags
are in `langs.json`, where `eng`, the old regionless tag, now resolves to
`eng-US`.

## What was wrong

- **The US lexicon was corrupt in a quarter of its rows.** `eng` was
  gruut's 124,384 rows behind a 44,249-word WikiPron fill that a
  conversion had mangled: *windiness* was stored as *w ˈaɪ ɪ n d ɪ n ə s*,
  *weybridge* as *w ˈeɪ ɪ b ɹ ɪ d͡ʒ*. Where a Wiktionary pronunciation
  exists for a fill word, the old row had the same phones 41% of the time.
  The fill is not used.
- **The British lexicon was never British for half its words.** 72,082
  words sit in both of WikiPron's "UK" and "US" files: the label was no
  attestation. Of the old rows 3,529 were written in American notation
  (*aborted* as *ə b ɔ ɹ t ɪ d*), 777 mixed; 48,024 showed no accent at all.
- **Neither lexicon carried stress in a usable way.** The British one had
  no stress mark in it. The American one glued the mark to the vowel while
  Wiktionary's puts it before the syllable.
- **The published `en-GB` bundle mixed the two accents**: 172,495 rows,
  of which 93,155 were gruut's American rows standing in under a British
  name.

## How each lexicon is built

All of it comes from one dump of English Wiktionary (kaikki's
`kaikki.org-dictionary-English.jsonl`, sha256 `ce2b80e5…`, last modified
2026-10-30), so that every accent is cut from the same corpus.

**`eng-US`**: gruut's en-US lexicon first, for every word it has; then
Wiktionary's US-labelled IPA; then Wiktionary's unlabelled IPA where its
notation is American or accent-neutral. gruut goes first against the
first plan, on the evidence. gruut is one dictionary with one convention;
Wiktionary's American rows are editorially uneven. On the guesser's
holdout (Phonetisaurus, the same trainer as every other language):

| lexicon | G2P exact | P2G exact |
|---|---|---|
| gruut's rows alone, new notation | 63.9% | 10.0% |
| gruut's rows alone, old notation | 63.2% | 9.0% |
| Wiktionary's American rows alone (57,053) | 40.5% | 6.2% |
| the whole US lexicon, gruut first | 56.6% | 7.5% |
| the whole US lexicon, Wiktionary first | 53.4% | 5.5% |
| the old `eng` (gruut + the corrupt fill) | 50.2% | 5.9% |

So the notation change costs the guesser nothing, gruut first is the
better order, and both beat the old lexicon. It is also the rule for
every other gruut language (merge_sources.py: "gruut rows win on word
conflicts").

**`eng-UK`**: Wiktionary's UK-labelled IPA; then unlabelled IPA whose
notation is British or accent-neutral; then, for a British row with
several syllables and no mark, the stress of the American row; then the
old WikiPron rows that nothing else yields, in British notation only.
There is no British dictionary to put first: gruut has none, and CMUdict
is American.

**The other accents**: Wiktionary's IPA labelled for that accent, and
nothing else. Each keeps its own notation. Australian is not British
symbols under other names but another phonemic analysis (GOAT is *ə ʉ*,
FACE *æ ɪ*), and no Piper voice exists in these accents to fold onto. A
symbol that fewer than three of an accent's own rows use drops its row.

**How a form is chosen.** A spelling's entries are taken in Wiktionary's
order, words before names, letters and affixes, and the first that yields
a row wins: *a* is the article, not the pronoun. Within an entry a
phonemic form comes before a narrow one, one labelled for US or UK and
nothing more before the rest, one with no note before one with a note.
A form noted as strong or stressed comes first, so that a function word
keeps its citation form (*you* is *j ˈ u*, not *j ə*); an article keeps
its weak one (*the* is *ð ə*). The name of a letter and a range of
pronunciations (*[bæθ~bɛəθ]*) are never taken. Combining forms
(*-ism*, *ecto-*) are not words. Every form of an entry is tried until one
reads cleanly: *sale* is first given as /seːl/, which is no English
phoneme, and then as /seɪl/. Wiktionary labels a British pronunciation
*England* or *Southern-England* in some entries (*card*, *become*); those
count as British.

## Notation decides an unlabelled pronunciation

Wiktionary's largest group of English pronunciations carries no accent
label at all: 92,537 of 289,712. They are what the old lexicons were
mostly made of, without anyone saying so. One is now admitted only by its
notation:

- British signs: *ɒ*, *əʊ*, *ɑː*, *ɔː*, *ɜː*, a centring diphthong.
- American signs: *ɝ*, *ɚ*, *oʊ*, a short *ɑ*, an *r* after a vowel with
  none after it.
- a form with signs of both is left out; with none it belongs to both.

On the labelled entries the test contradicts the label in 2.1% of the
US-labelled (1,186 of 56,415) and 0.2% of the UK-labelled (109 of
57,462): editors' slips, a US form written with *ɒ*. A labelled form
written in the other accent's vowels is passed over for the same reason,
and the word takes its next source. An *r* after a vowel is not held
against a labelled form, since RP is written with a linking *r* and now
and then with a rhotic one (*spɜːɹsən*); an optional *schwa* after an *r*
(*bæɹ(ə)l*) and an optional *r* (*kɑː(ɹ)*) are no sign at all.

## One notation

- A stress mark is a token of its own, directly before the stressed vowel.
  Wiktionary puts it before the syllable and gruut glues it to the vowel;
  the mark can always be moved to the vowel, never reliably to the syllable,
  since the onset is not marked.
- Primary stress only. Wiktionary's editors mark the secondary one in one
  form of a word and not in the next, and the `merged.tsv` every model has
  trained on had already dropped it.
- A diphthong is two tokens: gruut's *eɪ* is what Wiktionary writes *e ɪ*.
- One syllable and no mark takes the mark (*cat* *k ˈ æ t*): Wiktionary
  leaves it off 2,185 British and 2,449 American monosyllables. A bare *ə*
  does not: that is a weak form.
- An optional *(ɹ)* is read by the accent: said in the rhotic ones, not in
  the others. Every other optional part is said.
- In the American rows there is no length and a flap is *t*; the NURSE
  vowel is *ɚ* stressed or not, the stress mark saying which, as in gruut
  (Piper's lessac and ryan voices have no *ɝ*). Canada shares that. In the
  British rows *ɛː*, *ɪː*, *ʊː* are the centring diphthongs Wiktionary
  writes nine times in ten, and a stressed *əː* is *ɜː*.
- The American and the British rows use English phonemes only. A row with
  a French nasal vowel or a palatalised consonant is a foreign or a narrow
  transcription and is not used.

## What was measured

- **Every word of both great accents is sayable.** Against Piper's
  `en_GB-alan` (UK) and `en_US-lessac` (US) voices the drop is 0.00%
  (`scripts/audit_voice_tokens.py`). The other accents have no voice of
  their own; against the nearest English voice 0.3% (Scotland) to 8.5%
  (India) of their words hold a symbol it lacks, mostly narrow ones.
- **American stress predicts British stress on 97.1% of words.** On the
  words Wiktionary labels in both accents the primary falls on the same
  syllable in 21,888 of 22,540. The others are real differences
  (*dictator*, *formidable*, *marzipan*, *croquet*), so a row whose stress
  was carried over is counted apart, never as attested.
- **gruut and Wiktionary disagree on a third of the words they share.**
  Of 19,054 shared words the phones agree on 63% once the diphthongs are
  split: nearly all of the rest is the vowel of an unstressed syllable
  (*ɪ* against *ə*), a convention, not a pronunciation. This the rebuild
  does not touch.
- **All 240 words of a hand list of the commonest English are in both
  lexicons**, with the accent differences where they belong (*car* *k ˈ ɑ ɹ*
  against *k ˈ ɑː*, *were* *w ˈ ɚ* against *w ˈ ɜː*, *with* *θ* against *ð*).

## What it costs

- **7,421 words left the US lexicon, 3,491 the British one; 2,456 and
  3,900 came in.** Nearly all of those that left had only a pronunciation
  in the other accent's notation (6,217 of the US losses, 3,305 of the
  British), so the old lexicons had been carrying another accent's rows.
  Some are ordinary words: Wiktionary has no RP form for *abortion* or
  *aborted*, and none at all for *colour* or *theatre* (their entries hold
  an audio recording and nothing else). The British ones are listed with
  the reason in `staging/eng-UK/without-a-row.txt`: a to-do list for
  Wiktionary, and the way to find more words for the British lexicon.
- **698 American and 819 British rows have several syllables and no stress
  mark.** Wiktionary gives them none and there is no American row to carry
  one from.
- **The accents are small and their guessers weak.** The holdout guesser
  scores, G2P exact then P2G exact: Australia 36% / 9%, New Zealand 47% /
  10%, Canada 28% / 8%, Scotland 36% / 7%, India 10% / 7%, Ireland 28% /
  11%, Singapore 9% / 9%, South Africa 0% / 0% (108 words). They are
  dictionaries to look a word up in, not lexicons to guess from.
  Ireland is `Ireland` alone (385 words); `Northern-Ireland` (753 entries)
  is Ulster English, a different accent, and is not in it. South Africa,
  with 108 words, is below the corpus builder's floor of 200 rows: it is a
  bundle to look words up in and does not enter the training corpus.
- **Australian and New Zealand hold more than one notation.** Wiktionary
  writes the PRICE vowel of Australian as *ɑɪ*, *ɒɪ*, *ɑ̟ɪ* or *ɒ̈ɪ*
  according to the entry. The rows are left as attested.
- **No model has been trained on these lexicons yet.** The ByT5 run that
  does is the next one, and English is to be reported by accent and by
  source, on the words of the fixed test split.

## The frequent words, and three faults fixed the same day

Measured against English word frequencies (wordfreq), the American lexicon
covers nearly all ordinary vocabulary; the British one does not:

| most frequent words | American | British |
|---|---|---|
| 2,000 | 99.8% | 98.7% |
| 5,000 | 99.5% | 95.0% |
| 10,000 | 98.7% | 88.5% |
| 20,000 | 97.4% | 78.2% |
| 50,000 | 90.8% | 58.5% |

Of the 4,266 of the 20,000 most frequent words that the British lexicon
lacks, 2,952 are inflections (*levels*, *announced*, *families*), for which
Wiktionary gives an audio clip and no IPA; 3,785 have only an American
pronunciation recorded, many of them the same in both accents (*account*,
*shuttle*); 456 are abbreviations (*http*, *ceo*) that CMUdict has.

Three faults in the first build made this worse, and were fixed the same
day: the rules gave up on a word after its first form failed, a British
form was passed over when an optional *schwa* followed its *r*, and the
labels *England* and *Southern-England* were not taken. That brought 413
British words in (409 net) and 402 American.

What remains is the models' to fill until they are measured on it. For the
lookup bundles it is backfilled by `scripts/backfill_english.py`, where two
independent methods agree. The American row of a word the British lexicon
lacks is converted by the regular correspondences between the accents
(GOAT, the r after a vowel, LOT and BATH and CLOTH by the spelling);
espeak-ng's Received Pronunciation voice gives its own. Each alone is right
in about half of the attested words. Where they agree exactly, they are
right in 90.8% (British) and 90.4% (American), measured afresh on every
run on the words attested in both accents; of the rest about half differ
only in an unstressed vowel, and some are the better row (*accused*,
*afar*: Wiktionary's is the odd one). The methods agree on 52% of words.

| | words the lexicon lacks | kept | of the 20,000 most frequent |
|---|---|---|---|
| British | 96,581 | 42,989 | 2,429 of the 4,266 missing: with them 90.6% covered |
| American | 12,662 | 3,390 | |

The rows are in `staging/eng-UK/backfill.tsv` and
`staging/eng-US/backfill.tsv`, behind the lexicon in their bundles
(`extra_paths` in build.py): `en-GB` holds 122,738 entries and `en`
167,058. They are never merged into `merged.tsv`, so they do not train the
models, and the script refuses to write if the precision falls under 90%
(`--check` compares the committed files with what it makes now).

espeak-ng is GPLv3. Here it is a checker: each row kept is the American
or British attested row converted, in the lexicon's own notation;
espeak's string is compared with it and discarded. Nothing of espeak's
data is copied out, and nothing derived from espeak is trained on.

## Files

- `scripts/build_english_accents.py`: the builder (`--report` counts
  without writing). `scripts/test_english_accents.py`: its rules on fixed
  cases.
- `scripts/backfill_english.py`: the lookup backfill (`--check`, `--report`);
  `scripts/test_backfill_english.py`: its accent conversion on fixed cases.
- `scripts/merge_sources.py` learned a fill in Wiktionary's notation
  (`*.in-kaikki.tsv`), the mirror of `*.in-gruut.tsv`.
- `staging/<tag>/`: `kaikki.tsv` (Wiktionary's rows), `gruut.in-kaikki.tsv`
  or `wikipron.in-kaikki.tsv` (the other source, converted), `merged.tsv`,
  `english-accents.json`, the benchmark's logs. `staging/eng-UK/wikipron.tsv`
  is the old British scrape, kept as a source.
- `audit/voice-tokens/piper-en_US-{lessac-high,hfc_female-medium,ryan-high}.txt`:
  the American voices' inventories, from their `phoneme_id_map`.
- `scripts/audit_lexicon_recipes.py` rebuilds each of the ten from the
  dump, gruut and the old scrape, and compares byte for byte.
- Gone: `staging/eng/` (the corrupt fill) and `staging/en-GB/`.
  `staging/en/gruut.tsv` stays: it is gruut's lexicon, the builder's source.

For the training corpus these lexicons bring one change of their own: a
kept-out test word must stay out of every English accent's training rows,
since *car* under `eng-AU` tells a model how `car` is spelled as surely as
`eng-US` does. `build_corpus.py` in floravox-training does that. The corpus
built from this staging has 264 languages and 5,621,851 rows (v5, cancelled:
258 and 5,732,969). None of v4's 3,884 English test words (1,651 under `eng`,
1,431 under `eng-US`, 809 under `eng-UK`) is in its training or validation
rows; 3,714 of them are in its test split under `eng-US`, 1,779 under
`eng-UK`, and the rest wherever an accent holds them.

## The pair tables (2026-12-02)

The American bundle carries two convention pair tables for sherpa-onnx
2.x voices left without a phonemizer (`p2p-espeak.tsv`,
`p2p-misaki.tsv`; rust-tts-wrapper turns this lexicon into a lexicon in
the voice's own convention through them). A table is keyed on the
lexicon's pronunciation as written, and the rebuild changed the notation
of nearly every row: of the 126,556 words the old and the new lexicon
share, 18 are written the same way, and the old tables matched none of
the new rows. Shipping them beside the rebuilt lexicon would have broken
the path issue #7 was about, silently.

So they were made again for the new notation. The espeak table is what
`scripts/build_p2p_pairs.py espeak` builds from the bundle's lexicon and
CMUdict: 106,324 keys, covering 76% of the lexicon's rows (the old table
covered 46% of the old rows). As a check, the old table was re-keyed
word by word (each old key replaced by the same word's new pronunciation,
its target untouched): the two agree on 99.99% of their 106,167 shared
keys, and where they differ the fresh build is the better one (the
re-keyed table keeps a stale first-word-wins choice from the old
lexicon: *ode* mapped to another word's pronunciation). The misaki table
could not be built again, since the kokoro bundled lexicon it aligns
with is no longer where the script fetched it from: it ships re-keyed
(48,744 keys), covering the words the old table covered.

`build.py` now puts the tables in the bundle and names them in the
manifest entry (`p2p_pairs`), and `validate_release.py` refuses a bundle
that lacks a table its entry promises. v0.5.0 and v0.6.0 shipped
without them because the release was built by a script that did not know
about them. **When the American notation changes again, the tables must
be rebuilt before the release**, or they match nothing.
