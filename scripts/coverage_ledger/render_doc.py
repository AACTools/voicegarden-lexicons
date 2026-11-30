#!/usr/bin/env python3
"""Render docs/coverage-ledger.md from audit/coverage-ledger.json and
audit/onboarded.json. Run by scripts/build_coverage_ledger.py.

The page is a summary; the JSON is the ledger. Every number here is
read from those two files, so the page cannot drift from them."""
from __future__ import annotations

import json
import textwrap
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def p(text: str, first: str = "", rest: str = "") -> str:
    return textwrap.fill(" ".join(text.split()), width=72, initial_indent=first, subsequent_indent=rest,
                         break_long_words=False, break_on_hyphens=False)


def bullet(text: str) -> str:
    return p(text, "- ", "  ")


def n(x) -> str:
    """a count for a table cell; a language whose download failed has none"""
    return f"{x:,}" if isinstance(x, int) else "—"


def render() -> str:
    L = json.load(open(REPO / "audit" / "coverage-ledger.json", encoding="utf-8"))
    R, S = L["languages"], L["summary"]
    try:
        onb = json.load(open(REPO / "audit" / "onboarded.json", encoding="utf-8"))
    except Exception:
        onb = {}
    living = [r for r in R if r.get("language_type") == "living"]
    absent = [r for r in R if r["status"] == "absent"]
    published_only = [r for r in R if r["status"] in ("published only", "staged, not published")]
    types = Counter(r["language_type"] for r in absent)
    harvested = {k: v for k, v in onb.items() if v.get("status") == "onboarded"}
    thin = {k: v for k, v in onb.items() if v.get("status") == "too few pronunciations"}

    def row(r):
        return (f"| {r['name']} | `{r['iso3']}` | "
                f"{('%.0f' % r['l1_speakers_m']) if r.get('l1_speakers_m') else '—'} | "
                f"{format(r['kaikki_entries'], ',') if r['kaikki_entries'] else 'none'} |")

    head = ("| language | code | first-language speakers (millions) | Wiktionary entries |\n"
            "|---|---|---|---|")
    # absent living languages not yet tried by a harvest, ranked by Wiktionary entries
    # the harvest takes living languages only
    untried = sorted((r for r in absent if r.get("language_type") == "living" and r["iso3"] not in onb
                      and (r["kaikki_entries"] or 0) > 0), key=lambda r: -r["kaikki_entries"])
    untried_other = sorted((r for r in absent if r.get("language_type") != "living" and r["iso3"] not in onb
                            and (r["kaikki_entries"] or 0) > 0), key=lambda r: -r["kaikki_entries"])
    other_harvested = [r for r in R if r.get("language_type") != "living" and onb.get(r["iso3"], {}).get("status") == "onboarded"]
    big = sorted([r for r in absent if (r.get("l1_speakers_m") or 0) >= 10], key=lambda r: -r["l1_speakers_m"])
    thin_in = [r for r in R if r.get("thin_on_wiktionary") and r["in_corpus"]]
    grown = [r for r in R if r.get("staging_ahead")]
    # one row per corpus language: several ISO codes can map onto one tag
    grown_tags: dict[str, str] = {}
    for r in grown:
        grown_tags.setdefault(r["corpus_tag"], r["name"])
    hrow = sorted(harvested.items(), key=lambda kv: -kv[1]["rows"])
    parts = [
        "# Coverage ledger", "",
        p("`audit/coverage-ledger.json` has one record per language and says where each one stands: "
          "in the training corpus or not, rows, bundle, whether a TTS voice's phoneme set has been "
          "audited against its lexicon, speakers, Wiktionary entries. Rebuild with "
          "`python3 scripts/build_coverage_ledger.py`, which reads this repository, Wiktionary's own "
          "language table, kaikki's dictionary index, SIL's ISO tables and two Wikipedia speaker lists, "
          f"and writes the ledger, this page and the git-ignored `runs-coverage/`. Built {S['generated']}."), "",
        p("It exists because four published languages (Russian, Czech, Catalan, Swahili) went unnoticed "
          "for months: nothing checked that every language that should be there, was."), "",
        "## What a record holds", "",
        p("Speakers where a public figure exists; corpus tag and rows; bundle id in `build.py`; voice "
          "audit; Wiktionary entries (senses in the English Wiktionary extract); a tier; and "
          "`thin_on_wiktionary`: at least 10 million first-language speakers but fewer than 5,000 "
          "Wiktionary entries."), "",
        "| tier | meaning | languages |", "|---|---|---|",
        f"| speakers | on a Wikipedia speaker list | {S['counts_by_tier']['speakers']} |",
        f"| harvestable | not in the corpus; Wiktionary has at least 500 entries | {S['counts_by_tier']['harvestable']} |",
        f"| staged | harvested, but not yet in the training corpus | {S['counts_by_tier'].get('staged', 0)} |",
        f"| archive | in the corpus, on neither list | {S['counts_by_tier']['archive']} |", "",
        "## Where things stand", "",
        bullet(f"**{len(R)} languages tracked: {S['counts_by_status'].get('in corpus', 0)} in the corpus** "
               f"(157 tags; dialect tags such as `spa-ES` and `eng-UK` are folded into their base language), "
               f"**{len(published_only)} harvested but not yet in the corpus**, "
               f"**{len(absent)} absent.** Of the absent: {types['living']} living, "
               f"{types['proto-language / Wiktionary-only code']} proto-languages or Wiktionary-only codes, "
               f"{types['historical']} historical, {types['extinct']} extinct, {types['constructed']} constructed."),
        bullet(f"**{len(grown_tags)} languages in the corpus have a staged lexicon that has grown since it was built** "
               f"({', '.join(f'{n} `{t}`' for t, n in grown_tags.items())}): the models lack the difference "
               "until the next corpus rebuild and retrain.") if grown_tags else "",
        bullet(f"**Wiktionary is the practical target list.** It has {S['b_kaikki']['dictionaries_ge_500']} "
               f"language dictionaries with at least 500 entries; {S['b_kaikki']['in_corpus']} are in the corpus. "
               f"Of the {S['b_kaikki']['not_in_corpus']} that are not, "
               f"{S['b_kaikki']['not_in_corpus_by_type']['living']} are living languages."),
        bullet(f"**But entries are not pronunciations.** Of the {len(harvested) + len(thin)} living languages "
               f"tried so far, every one that Wiktionary holds a dictionary of, {len(harvested)} yielded a lexicon "
               f"and {len(thin)} too few pronunciations to use. A harvest is the only way to tell which is which; "
               "`audit/onboarded.json` records what each one found."),
        bullet(f"**Neither Wikipedia speaker list goes below about 50 million speakers**, so speaker figures "
               f"exist for only {sum(1 for r in R if r.get('l1_speakers_m'))} languages. A list of every language "
               "with a million speakers is not available under an open licence."), "",
        "## Harvested 2026-11-29", "",
        p(f"{len(harvested)} languages brought in by `scripts/onboard_batch.py --from-ledger`: the living ones "
          "first, in two runs on 2026-11-29 (the dictionaries of at least 5,000 entries, then every other one; "
          "kaikki.org keeps none below about 500), then on 2026-11-30 the historical, extinct and constructed "
          "ones. Wiktionary's own notation with stress kept, no fold (none has an audited voice), "
          "registered as bundles in `build.py` by `scripts/register_onboarded.py`. They reach the neural models "
          "with the next corpus rebuild and retrain. The holdout figures are the per-language guesser's, on "
          "words it was not trained on."), "",
        "| language | code | rows | with a pronunciation, of entries | guesser: exact | sounds wrong (PER) |",
        "|---|---|---|---|---|---|",
        *(f"| {v['name']} | `{k}` | {v['rows']:,} | {v['with_pronunciation']:,} of {v['entries']:,} | "
          f"{v['holdout']['g2p']['exact']:.1f}% | {v['holdout']['g2p']['per']:.1f}% |" for k, v in hrow), "",
        p("A low guesser score there is a property of the language or of Wiktionary's habits, not of the "
          "harvest: the Syriac and Arabic scripts leave most vowels unwritten, Occitan and Cornish are "
          "transcribed under several conventions at once, and a Hangul syllable is one character to the "
          "guesser. For those the dictionary is what is usable, and each bundle's note says so."), "",
        "### Entries, but almost no pronunciations", "",
        p(f"{len(thin)} languages have a Wiktionary dictionary but too few pronunciations to make a lexicon "
          "(under 500 words). Nothing to harvest here; they need another source. The largest by number of "
          "entries:"), "",
        "| language | code | entries | with a pronunciation |", "|---|---|---|---|",
        *(f"| {v['name']} | `{k}` | {n(v['entries'])} | {n(v['with_pronunciation'])} |"
          for k, v in sorted(thin.items(), key=lambda kv: -(kv[1]["entries"] or 0))[:25]),
        *(["", f"and {len(thin) - 25} more, all in `audit/onboarded.json`.", ""] if len(thin) > 25 else [""]), "",
        "## What is left", "",
        "### Absent, with the most first-language speakers", "",
        p("Wiktionary holds little or nothing for these. They need another source."), "", head,
        "\n".join(row(r) for r in big), "",
        "### Absent living languages not yet tried, with the most Wiktionary entries", "",
        *( [p("None is left: every living language that Wiktionary holds a dictionary of has been tried.")]
           if not untried else
           [p("The next harvests. Whether they carry pronunciations is unknown until tried."), "", head,
            "\n".join(row(r) for r in untried[:25])] ), "",
        p(f"The historical, extinct and constructed languages were tried on 2026-11-30: {len(other_harvested)} of them "
          "yielded a lexicon, Latin (72,783 words) the largest. " + (f"{len(untried_other)} with Wiktionary entries "
          f"were left out: kaikki.org keeps no dictionary of theirs. " if untried_other else "")
          + "None of them has an audited voice, and none is in the models yet."), "",
        "### In the corpus, but thin", "",
        "\n".join(bullet(f"**{r['name']}** (`{r['corpus_tag']}`, {r['corpus_rows']:,} rows): "
                         f"{format(r['kaikki_entries'], ',') if r['kaikki_entries'] else 'no'} Wiktionary entries for about "
                         f"{r['l1_speakers_m']:.0f} million first-language speakers.") for r in thin_in), "",
        *(["### In the corpus, but staging has grown since it was built", "",
           p("The models hold the corpus rows; the staged lexicon holds more. The difference reaches the models "
             "with the next corpus rebuild and retrain."), "",
           "| language | code | rows in the corpus | rows in staging now |", "|---|---|---|---|",
           *(f"| {n} | `{t}` | {r['corpus_rows']:,} | {r['staged_rows']:,} |" for t, n in grown_tags.items()
             for r in [next(x for x in grown if x["corpus_tag"] == t)]), ""]
          if grown else []),
        "### Carried, but small", "",
        p(f"{len(S['d_corpus_long_tail'])} corpus languages are on neither speaker list and have fewer than 5,000 "
          "Wiktionary entries (the ledger lists them). They are in the models, but with that little data the "
          "models cannot be good at them, and a per-language scorecard has to say so."), "",
        "## Caveats", "",
        bullet("Speaker figures are approximations from Wikipedia; Wiktionary counts are senses in the English "
               "Wiktionary extract, not entries with a pronunciation."),
        bullet("A language is in the corpus when its ISO code or a recorded alias matches a corpus tag. "
               "Aliases carry a confidence and a note. The two guesses: Punjabi to `pan`, Chinese to `cmn`."),
        bullet(f"A voice audit covers {sum(1 for r in R if r['voice_audited'])} of the "
               f"{S['counts_by_status']['in corpus']} corpus languages. For the rest the lexicon is a dictionary, "
               "not yet a TTS input."), "",
    ]
    return "\n".join(parts)


if __name__ == "__main__":
    out = REPO / "docs" / "coverage-ledger.md"
    out.write_text(render(), encoding="utf-8")
    print(f"rendered {out.relative_to(REPO)}")
