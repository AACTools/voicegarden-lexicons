#!/usr/bin/env bash
# The from-audio campaign for one Common Voice locale: MFA forced alignment
# of the validated clips, with pronunciations from a G2P trained on the
# staged seed, and rows for the words the seed lacks (the lv recipe,
# docs/data-sources.md "Common Voice (CC0) + MFA forced alignment").
#
#   scripts/align_cv_locale.sh <tag> <cv-dir> [slice-clips]
#
#   <tag>       the staging folder of the locale (est, gle, lav)
#   <cv-dir>    an extracted cv-corpus locale directory (validated.tsv + clips/)
#   slice-clips how many clips the acoustic model is trained on, 15000 by
#               default — all of them when the corpus is smaller
#
# Everything is written under runs-cv-scope/ (gitignored), with a log per step:
#   <tag>-seed.dict      the staged lexicon as an MFA dictionary
#   <tag>-g2p.zip        Phonetisaurus trained on it: how a word the seed
#                        lacks is read, in the seed's conventions
#   <tag>-corpus/        the validated clips as an MFA corpus (symlinks, .lab)
#   <tag>-corpus-slice/  the part the acoustic model is trained on
#   <tag>-acoustic.zip   the acoustic model
#   <tag>-aligned/       the TextGrids
#   <tag>-harvested.tsv  every word the alignment carries, with its vote
#   <tag>-new.tsv        the rows of it whose word the seed lacks: the fill
#
# A step whose output already exists is skipped, so the script can be re-run
# after an interruption. `MFA=/path/to/mfa` overrides the aligner if it is not
# on PATH; the aligner's environment must have its own bin on PATH (openfst).
#
# What is staged from <tag>-new.tsv, and under what name, is a per-language
# decision: lv folded it to the voice (scripts/fold_latvian_cvfill.py) and kept
# it out of merged.tsv as staging/lav/cv-fill.tsv, which merge_sources.py
# unions in behind the Wiktionary rows.
set -euo pipefail

if [ $# -lt 2 ] || [ $# -gt 3 ]; then
  sed -n '2,30p' "$0" >&2
  exit 2
fi
TAG=$1
CV_DIR=$2
SLICE=${3:-15000}
REPO=$(cd "$(dirname "$0")/.." && pwd)
WORK="$REPO/runs-cv-scope"
SEED="$REPO/staging/$TAG/merged.tsv"
MFA=${MFA:-mfa}
cd "$REPO"

[ -f "$SEED" ] || { echo "no seed lexicon at $SEED" >&2; exit 1; }
[ -f "$CV_DIR/validated.tsv" ] && [ -d "$CV_DIR/clips" ] || { echo "$CV_DIR is not a cv-corpus locale dir (need validated.tsv + clips/)" >&2; exit 1; }
command -v "$MFA" >/dev/null || { echo "mfa not found: put the aligner's environment bin on PATH or set MFA=" >&2; exit 1; }
mkdir -p "$WORK"

# 1. the seed as an MFA dictionary, and the G2P that reads the words it lacks
cp "$SEED" "$WORK/$TAG-seed.dict"
if [ -s "$WORK/$TAG-g2p.zip" ]; then
  echo "g2p: $WORK/$TAG-g2p.zip is there"
else
  echo "g2p: training on $(wc -l < "$WORK/$TAG-seed.dict") seed rows"
  "$MFA" train_g2p "$WORK/$TAG-seed.dict" "$WORK/$TAG-g2p.zip" --clean > "$WORK/$TAG-g2p.log" 2>&1
fi

# 2. the validated clips as an MFA corpus (speaker dirs of symlinked audio + .lab)
CLIPS=$(($(wc -l < "$CV_DIR/validated.tsv") - 1))
if [ -d "$WORK/$TAG-corpus" ]; then
  echo "corpus: $WORK/$TAG-corpus is there"
else
  echo "corpus: $CLIPS validated clips"
  python3 scripts/prep_mfa_corpus.py --cv-dir "$CV_DIR" --seed "$SEED" \
    --out "$WORK/$TAG-corpus" | tee "$WORK/$TAG-corpus.log"
fi
if [ "$CLIPS" -le "$SLICE" ]; then
  TRAIN_CORPUS="$WORK/$TAG-corpus"
else
  TRAIN_CORPUS="$WORK/$TAG-corpus-slice"
  if [ -d "$TRAIN_CORPUS" ]; then
    echo "slice: $TRAIN_CORPUS is there"
  else
    echo "slice: the first $SLICE clips"
    python3 scripts/prep_mfa_corpus.py --cv-dir "$CV_DIR" --seed "$SEED" \
      --out "$TRAIN_CORPUS" --max-clips "$SLICE" | tee "$WORK/$TAG-slice.log"
  fi
fi

# 3. the acoustic model
if [ -s "$WORK/$TAG-acoustic.zip" ]; then
  echo "train: $WORK/$TAG-acoustic.zip is there"
else
  echo "train: $(find "$TRAIN_CORPUS" -name '*.lab' | wc -l) clips -> $WORK/$TAG-acoustic.zip"
  "$MFA" train "$TRAIN_CORPUS" "$WORK/$TAG-seed.dict" "$WORK/$TAG-acoustic.zip" \
    --g2p_model_path "$WORK/$TAG-g2p.zip" --clean > "$WORK/$TAG-train.log" 2>&1
  grep -E 'Completed training|Everything took' "$WORK/$TAG-train.log" || true
fi

# 4. the alignment of the whole corpus
if [ -d "$WORK/$TAG-aligned" ] && [ -n "$(find "$WORK/$TAG-aligned" -name '*.TextGrid' -print -quit)" ]; then
  echo "align: $WORK/$TAG-aligned is there"
else
  echo "align: $(find "$WORK/$TAG-corpus" -name '*.lab' | wc -l) clips -> $WORK/$TAG-aligned"
  "$MFA" align "$WORK/$TAG-corpus" "$WORK/$TAG-seed.dict" "$WORK/$TAG-acoustic.zip" "$WORK/$TAG-aligned" \
    --g2p_model_path "$WORK/$TAG-g2p.zip" --clean > "$WORK/$TAG-align.log" 2>&1
  grep -E 'Everything took' "$WORK/$TAG-align.log" || true
fi

# 5. the harvest: a pronunciation ships when it holds at least two alignments
#    and most of that word's, and no interval of it is a silence or noise mark
echo "harvest: $(find "$WORK/$TAG-aligned" -name '*.TextGrid' | wc -l) TextGrids"
python3 scripts/harvest_voxcommunis.py --grid-dir "$WORK/$TAG-aligned" \
  --out "$WORK/$TAG-harvested.tsv" --min-votes 2 | tee "$WORK/$TAG-harvest.log"

# 6. the fill: the harvested words the seed does not have
python3 - "$SEED" "$WORK/$TAG-harvested.tsv" "$WORK/$TAG-new.tsv" <<'PY'
import sys
seed, harvested, out = sys.argv[1:4]
TAB, NL = chr(9), chr(10)
have = {line.partition(TAB)[0] for line in open(seed, encoding="utf-8")}
rows = [line.rstrip(NL) for line in open(harvested, encoding="utf-8") if TAB in line]
new = [r for r in rows if r.split(TAB, 1)[0] not in have]
open(out, "w", encoding="utf-8").write(NL.join(new) + (NL if new else ""))
print(f"new: {len(new):,} of {len(rows):,} harvested words are not in the seed -> {out}")
PY
