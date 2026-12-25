# Cutting a release

A release is built and cut on the release machine. CI has no job on a tag:
the job that used to run built the base tier only, for about three hours,
and uploaded it over the release's assets, so it shipped without the pair
tables (#7) and would have left `expanded.json` pointing at bundles whose
hashes no longer matched. The cheap gate on `main` (`cargo test`, clippy,
a Python syntax check) is the only thing CI runs for a release; everything
below runs locally first.

## What ships

| Files | Tier | Read by |
|---|---|---|
| `lexicons.json`, `<tag>.tar.gz` for each of its entries | base | `LexiconArchive::default_archive()` |
| `expanded.json`, eleven more `<tag>.tar.gz` (`deu`, `fra`, `swe`, ...) | expanded | `LexiconArchive::default_expanded()` |

A GitHub release and the Hub dataset hold exactly these files, flat, with
the same hashes. The crate opens `<tag>.fst` inside a bundle, so every tag
in `expanded.json` has a bundle under that tag: seventeen are base bundles
of the same name, eleven are their own.

## Steps

1. **Tools.** `floravox-fst-compile` and `floravox-train-phonetisaurus`
   0.8.5 on the PATH (`cargo install --locked --version 0.8.5 floravox-g2p
   --bin floravox-fst-compile --bin floravox-train-phonetisaurus`). With
   training a language takes about a minute, the large ones longer: about
   25 minutes for the base tier, on six cores.

2. **Base tier.**
   `python3 build.py --out dist --version vX.Y.Z`.
   Run it in the foreground or with `python3 -u`: redirected output is
   otherwise buffered until the end, and an empty log means nothing either
   way.

3. **The expanded tier's own bundles.**
   `python3 build.py --langs deu,eng-US,fas,fra,ita,nld,por-BR,por-PT,spa-ES,spa-LatAm,swe
   --out dist/expanded-build --version vX.Y.Z`.
   They are marked `tier: expanded` in `build.py`, so the default build
   leaves them out of `lexicons.json`, where they would sit beside a bundle
   of the same language (`deu` next to `de`) and answer for the same voices.

4. **`expanded.json`.**
   `python3 scripts/make_expanded_manifest.py --base dist/lexicons.json
   --previous <last release's expanded.json> --previous-bundles <the last
   release's eleven own bundles, downloaded beside its expanded.json>
   --built dist/expanded-build/lexicons.json --out dist`, then remove
   `dist/expanded-build`. The script copies the eleven bundles beside the
   manifest and lists every tag the last release answered; it fails if one
   has neither a base bundle, a built bundle, nor a previous bundle to keep
   (`--keep`). With `--previous-bundles` each own bundle is compared row by
   row with its predecessor: one that is not the same rows needs a `note` in
   `build.py` saying why, or the script stops. Without that flag it stops on
   the first own bundle that has no note, so do not leave it out, and remove
   `dist/expanded-build` only once `expanded.json` is written.

5. **The gate.**
   `make check-release BASELINE=<last release's lexicons.json>`: crate tests,
   clippy, `validate_release.py` (schema, every hash, the pair tables a
   manifest entry promises, the voice-resolution table, that every
   bundle tag resolves to a model tag, the common words a consumer's
   number normalizer looks up, that no lexicon key contains whitespace
   (a multi-word key is never looked up), that every entry's `phones` is
   the set of tokens in its lexicon, and that no bundle of the baseline has
   gone or shrunk unless it is written down in `SHRINK_ON_PURPOSE`),
   `audit_voice_tokens.py`, and the consumer smoke
   test through the real fetcher against `dist/`.

6. **Notes and numbers.**
   `scripts/manifest_diff.py <last release's lexicons.json> dist/lexicons.json`
   for what was added, grown and shrunk; `python3 scripts/readme_bundles.py dist/lexicons.json`
   for the README's size line and bundle list (their links carry no version); the Hub
   card from `docs/dataset-card.template.md` with
   `scripts/make_dataset_card.py`.

7. **Commit, push, tag.** Commit the build table, scripts and docs; push
   `main` and wait for the gate. Then
   `gh release create vX.Y.Z dist/* --title vX.Y.Z --notes-file notes.md`,
   which tags the commit the gate ran on.

8. **Hub.** `python3 scripts/hub_upload.py dist vX.Y.Z` uploads the same
   files to the dataset `willwade/floravox-lexicons`, tags the commit
   `vX.Y.Z`, then downloads the tag again and compares every file with
   `dist/` (`--verify-only` for a release that is already up). The folder
   must hold exactly the release: the card, the two manifests and their
   bundles.

9. **After.** The Makefile's `BASELINE` names this release's manifest, set
   in the release commit itself, so the next release is gated against it.
   Add a progress comment to the data-backlog issue.

## On purpose

- **Pair tables.** The American bundle carries `p2p-espeak.tsv` and
  `p2p-misaki.tsv`, named in its manifest entry. They are keyed on the
  lexicon's pronunciation as written: whenever the American notation
  changes, rebuild them (`docs/english-accents.md`) before step 2.
- **A smaller bundle** fails the gate unless it is in `SHRINK_ON_PURPOSE`
  with its floor and the reason.
- **No distilled rows.** Since v0.7.0 no release ships pronunciations a
  model guessed (`docs/distill-audit.md`; issue #14).
- **Lookup-only rows.** Two bundles carry rows that no dictionary
  attests, for looking a word up: the English backfill
  (`docs/english-accents.md`) and Gujarati's lookup tier, 38 number
  words and the most frequent words of running text that the lexicon
  lacks (`scripts/backfill_gujarati.py`), each kept where two
  independent readers agree. They sit behind the lexicon (`extra_paths`
  in build.py) and never in `merged.tsv`, so they do not train the ByT5
  models. `python3 scripts/backfill_english.py --check` and
  `python3 scripts/backfill_gujarati.py --check` before step 2. The
  Gujarati tier is ranked on the prose of the whole Gujarati Wikipedia
  (`--scope`, kept in `staging/guj/lookup-candidates.json`), which is a
  36 MB download done once: re-rank only with a reason.
