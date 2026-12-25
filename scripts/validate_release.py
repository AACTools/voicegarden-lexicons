#!/usr/bin/env python3
"""Local pre-release validation — everything CI used to check, offline.

Replaces the bundle-build/smoke steps of the old CI: run locally before
pushing and cutting a release (`make check-release`). Checks:

  1. manifest schema (dist/lexicons.json vs schema.json)
  2. every manifest asset exists and matches its sha256
  3. every bundle opens and ships lexicon.txt + NOTICE (+ .fst/.pho
     for base bundles, phonetisaurus.fst everywhere)
  4. lexicon.txt is well-formed (`word\\tphones`, non-empty spaced
     phones) and its line count matches the manifest entry
  5. voice-locale resolution table: every sherpa piper voice locale
     resolves to the intended bundle; the blocked set stays blocked
  6. model-tag resolution: every bundle tag resolves to a ByT5 corpus
     tag (langs.json + floravox-g2p's handwritten fallback), or is a
     documented pass-through
  7. the common words of a bundle's closed class (the numbers a
     consumer's normalizer spells out) are all in its lexicon
  8. no lexicon key contains whitespace: a multi-word key can never
     be looked up one token at a time
  9. every entry's `phones` is the set of tokens in its lexicon: all of
     them, and nothing else

Usage: python3 scripts/validate_release.py [--dist dist] [--expanded dist/expanded-v2]
Exit code 1 on any failure.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import backfill_gujarati  # noqa: E402  (the Gujarati number words, the list itself)

# bundle tag -> (what the words are, the words). A consumer spells these out
# and looks them up like any other word; a bundle that lacks one drops it
# (#18: 38 of Gujarati's numbers were in no row of the bundle). The lists
# live with the code that makes the rows.
COMMON_WORDS: dict[str, tuple[str, list[str]]] = {
    "gu": ("numbers 0-99 as CLDR's spellout-cardinal spells them, then સો, હજાર, લાખ, કરોડ; "
           "rust-tts-wrapper's GujaratiNormalizer",
           [*backfill_gujarati.NUMBERS, *backfill_gujarati.SCALE]),
}

# voice locale -> expected bundle in the BASE manifest; must mirror
# examples/consumer_smoke.rs (the smoke covers the expanded tier below)
RESOLUTION = {
    "de_DE": "de", "en_US": "en", "en_GB": "en-GB", "fr_FR": "fr",
    "es_ES": "es", "it_IT": "it", "pt_BR": "pt", "ru_RU": "ru",
    "ca_ES": "ca", "cs_CZ": "cs", "fa_IR": "fa", "nl_NL": "nl",
    "sv_SE": "sv", "sw_CD": "sw",
    "af_ZA": "af", "cy_GB": "cy", "et": "et", "eu_ES": "eu", "ga": "ga",
    "gu_IN": "gu", "hr": "hr", "sr_RS": "sr", "kk_KZ": "kk",
    "lb_LU": "lb", "lt": "lt", "ml_IN": "ml", "mt": "mt",
    "no_NO": "no", "sq_AL": "sq", "yue": "yue",
    "hu_HU": "hu", "ka_GE": "ka", "zh_CN": "zh", "ko_KO": "ko",
    "uk_UA": "uk", "vi_VN": "vi", "ne_NP": "ne", "lv_LV": "lv",
    "ku_TR": "ku", "tn_ZA": "tn",
}
# voice locale -> expected bundle in the EXPANDED manifest
EXPANDED_RESOLUTION = {
    "fi_FI": "fin", "is_IS": "isl", "pl_PL": "pol",
    "nb_NO": "nob", "sv_SE": "swe",
}
BLOCKED = {}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_manifest_schema(manifest: dict) -> list[str]:
    errs: list[str] = []
    try:
        import jsonschema  # noqa: F401
    except ImportError:
        # minimal structural checks without the dependency
        if manifest.get("format") != "voicegarden-lexicons/1":
            errs.append("manifest.format is not voicegarden-lexicons/1")
        for e in manifest.get("languages", []):
            for key in ("lang", "bcp47", "entries", "license", "file", "sha256"):
                if key not in e:
                    errs.append(f"entry {e.get('lang', '?')} missing {key}")
        return errs
    schema = json.loads((REPO / "schema.json").read_text())
    try:
        jsonschema.validate(manifest, schema)
    except jsonschema.ValidationError as ex:  # type: ignore[attr-defined]
        errs.append(f"schema: {ex.message}")
    return errs


def check_bundles(manifest: dict, dist: Path) -> tuple[list[str], int]:
    errs: list[str] = []
    bundles = 0
    for e in manifest["languages"]:
        path = dist / e["file"]
        if not path.exists():
            errs.append(f"{e['lang']}: missing {path}")
            continue
        if sha256(path) != e["sha256"]:
            errs.append(f"{e['lang']}: sha256 mismatch")
            continue
        try:
            with tarfile.open(path) as tar:
                names = set(tar.getnames())
                for need in ("lexicon.txt", "NOTICE"):
                    if need not in names:
                        errs.append(f"{e['lang']}: bundle lacks {need}")
                # phonetisaurus.fst is optional (dictionary-only bundles
                # ship without — manifest entry carries phonetisaurus: null)
                if e.get("phonetisaurus") is not None and "phonetisaurus.fst" not in names:
                    errs.append(f"{e['lang']}: bundle lacks phonetisaurus.fst")
                # the convention pair tables the manifest promises (the American
                # bundle for sherpa-onnx 2.x espeak-orphaned voices): v0.5.0 and
                # v0.6.0 shipped without them (#7)
                for table in e.get("p2p_pairs", ()):
                    if table not in names:
                        errs.append(f"{e['lang']}: bundle lacks {table}")
                lex = tar.extractfile("lexicon.txt")
                if lex is None:
                    errs.append(f"{e['lang']}: lexicon.txt unreadable")
                    continue
                n = 0
                phrase_key = None
                tokens: set[str] = set()
                whole = True
                for i, line in enumerate(io.TextIOWrapper(lex, encoding="utf-8")):
                    word, sep, phones = line.partition("\t")
                    if not sep or not word.strip() or not phones.strip():
                        errs.append(f"{e['lang']}: malformed lexicon line {i + 1}")
                        whole = False
                        break
                    if phrase_key is None and any(c.isspace() for c in word):
                        phrase_key = (i + 1, word)
                    tokens.update(phones.split())
                    n += 1
                if phrase_key is not None:
                    errs.append(f"{e['lang']}: lexicon line {phrase_key[0]} has a multi-word key "
                                f"({phrase_key[1]!r}), which no per-token lookup reaches")
                if n != e["entries"]:
                    errs.append(
                        f"{e['lang']}: lexicon has {n} lines, manifest says {e['entries']}"
                    )
                # `phones` is what a consumer maps onto another alphabet without
                # opening the bundle (voicegarden-lexicons#19), so it has to be
                # the lexicon's own tokens: all of them, and nothing else
                if whole:
                    if "phones" not in e:
                        errs.append(f"{e['lang']}: manifest entry carries no phones")
                    elif e["phones"] != sorted(tokens):
                        missing = sorted(tokens - set(e["phones"]))
                        stray = sorted(set(e["phones"]) - tokens)
                        errs.append(f"{e['lang']}: phones is not the lexicon's tokens: "
                                    f"{len(missing)} of the lexicon's are missing, {len(stray)} are not in it")
                notice = tar.extractfile("NOTICE")
                if notice is not None:
                    text = notice.read().decode()
                    if "CC BY-SA" not in text and "BSD" not in text and "MIT" not in text:
                        errs.append(f"{e['lang']}: NOTICE carries no license")
                bundles += 1
        except tarfile.TarError as ex:
            errs.append(f"{e['lang']}: cannot open bundle: {ex}")
    return errs, bundles


def check_common_words(manifest: dict, dist: Path) -> tuple[list[str], int, int]:
    """every word of a bundle's closed class is in its lexicon.
    Returns (failures, words checked, bundles checked)."""
    errs: list[str] = []
    words_checked = bundles = 0
    for e in manifest["languages"]:
        if e["lang"] not in COMMON_WORDS:
            continue
        why, words = COMMON_WORDS[e["lang"]]
        path = dist / e["file"]
        if not path.exists():
            continue                      # check_bundles reports the missing bundle
        try:
            with tarfile.open(path) as tar:
                lex = tar.extractfile("lexicon.txt")
                have = {line.split("\t", 1)[0] for line in io.TextIOWrapper(lex, encoding="utf-8")}
        except tarfile.TarError as ex:
            errs.append(f"{e['lang']}: cannot open bundle: {ex}")
            continue
        bundles += 1
        words_checked += len(words)
        missing = [w for w in words if w not in have]
        if missing:
            shown = " ".join(missing[:12]) + (" …" if len(missing) > 12 else "")
            errs.append(f"{e['lang']}: {len(missing)} of {len(words)} words every text has are not in the bundle "
                        f"({why}): {shown}")
    return errs, words_checked, bundles


def resolve(manifest: dict, want: str) -> str | None:
    """Mirrors LexiconArchive::entry(): exact lang, exact bcp47, then
    longest-shared-bcp47-prefix with plain ids winning ties."""
    want = want.lower().replace("_", "-")
    short = want.split("-")[0]
    langs = manifest["languages"]
    for e in langs:
        if e["lang"].lower() == want or e["bcp47"].lower() == want:
            return e["lang"]
    want_parts = want.split("-")
    best, best_key = None, -1
    for e in langs:
        p = e["bcp47"].split("-")[0]
        if p != short:
            continue
        parts = e["bcp47"].lower().split("-")
        shared = 0
        for a, b in zip(want_parts, parts):
            if a != b:
                break
            shared += 1
        key = shared * 2 + int(e["lang"].lower() == short)
        if key > best_key:
            best, best_key = e["lang"], key
    return best


def check_resolution(base: dict, expanded: dict | None) -> list[str]:
    errs: list[str] = []
    for voice, want in RESOLUTION.items():
        got = resolve(base, voice)
        if got != want:
            errs.append(f"base: {voice}: resolved to {got!r}, expected {want!r}")
    if expanded is not None:
        for voice, want in EXPANDED_RESOLUTION.items():
            got = resolve(expanded, voice)
            if got != want:
                errs.append(f"expanded: {voice}: resolved to {got!r}, expected {want!r}")
    for voice, why in BLOCKED.items():
        got = resolve(base, voice) or (resolve(expanded, voice) if expanded else None)
        if got is not None:
            errs.append(f"{voice}: documented blocked:{why} but resolves to {got!r}")
    return errs


# Bundle tags that pass through floravox-g2p's model-tag resolution
# unchanged, deliberately. A bundle tag normally resolves (via
# langs.json, or the handwritten fallback mirrored below) to the
# corpus tag the ByT5 models expect; on a lookup miss the input
# passes through and the models see an untrained tag. Documented
# exceptions only — anything else failing here shipped unregistered
# (the ku gap, #17).
MODEL_TAG_PASSTHROUGH: dict[str, str] = {
    "hr": "corpus tag is hbs (#15)",
    "sr": "corpus tag is hbs (#15)",
    "en-cmudict": "CMUdict dictionary bundle; no ByT5 corpus tag by design",
}

# Handwritten fallback tables mirrored from floravox-g2p
# crates/floravox-g2p/src/lang.rs (LangMap::handwritten: VARIETY +
# ISO3); keep in sync with it. floravox-g2p overlays langs.json on
# top of these, exactly as model_tag_index below does.
_MODEL_VARIETY = [
    ("eng-US", "en-US", ["en_US", "eng-us", "en"]),
    ("eng-UK", "en-GB", ["en_GB", "eng-uk", "en-RP"]),
    ("por-BR", "pt-BR", ["pt_BR", "por-br"]),
    ("por-PT", "pt-PT", ["pt_PT", "por-pt", "pt"]),
    ("spa-ES", "es-ES", ["es_ES", "spa-es", "es"]),
    ("spa-LatAm", "es-419", ["es_LatAm", "spa-latam", "es-MX", "es-AR"]),
]
_MODEL_ISO3 = {
    "deu": "de", "fra": "fr", "ita": "it", "nld": "nl", "rus": "ru",
    "pol": "pl", "fin": "fi", "swe": "sv", "dan": "da", "nob": "nb",
    "isl": "is", "cat": "ca", "ces": "cs", "slk": "sk", "slv": "sl",
    "hun": "hu", "ron": "ro", "bul": "bg", "ukr": "uk", "ell": "el",
    "tur": "tr", "ara": "ar", "heb": "he", "fas": "fa", "hin": "hi",
    "ben": "bn", "tam": "ta", "tel": "te", "kan": "kn", "mal": "ml",
    "guj": "gu", "pan": "pa", "urd": "ur", "vie": "vi", "tha": "th",
    "ind": "id", "zsm": "ms", "tgl": "tl", "jpn": "ja", "kor": "ko",
    "afr": "af", "amh": "am", "hau": "ha", "yor": "yo", "ibo": "ig",
    "zul": "zu", "xho": "xh", "swh": "sw", "mlt": "mt", "eus": "eu",
    "glg": "gl", "lat": "la", "lit": "lt", "lav": "lv", "est": "et",
    "sqi": "sq", "mkd": "mk", "hye": "hy", "kat": "ka", "aze": "az",
    "kaz": "kk", "uzb": "uz", "mon": "mn", "cmn": "zh", "yue": "yue",
    "nan": "nan", "wuu": "wuh", "hsn": "hsn", "hak": "hak", "gan": "gan",
    "epo": "eo", "gle": "ga", "cym": "cy", "gla": "gd", "bre": "br",
    "grc": "grc", "ang": "ang",
}


def model_tag_index() -> tuple[dict[str, str], set[str]]:
    """(lookup, known corpus tags), mirroring floravox-g2p
    LangMap::from_json (handwritten fallback, then langs.json).
    The known set is every corpus tag the tables name (langs.json
    keys, variety tags, ISO3 codes) — registration, as opposed to a
    hyphenated tag (ben-Rarh, eng-US) whose underscore-normalised
    lookup misses and which passes through as itself, correctly."""
    by: dict[str, str] = {}
    known: set[str] = set()
    for tag, bcp47, aliases in _MODEL_VARIETY:
        by[tag] = tag
        known.add(tag)
        by[bcp47.replace("-", "_")] = tag
        for a in aliases:
            by[a] = tag
    for iso3, bcp47 in _MODEL_ISO3.items():
        by[iso3] = iso3
        known.add(iso3)
        by[bcp47] = iso3
    langs = json.loads((REPO / "langs.json").read_text())["languages"]
    for tag, entry in langs.items():
        by[tag] = tag
        known.add(tag)
        if bcp47 := entry.get("bcp47"):
            by[bcp47.replace("-", "_")] = tag
        for a in entry.get("aliases", []):
            by[a] = tag
    return by, known


def _passes_through(by: dict[str, str], known: set[str], want: str) -> bool:
    """True when LangMap::resolve(want) returns want unchanged via a
    lookup miss (exact, then case-insensitive) and want is not a
    known corpus tag — unregistered, not merely self-mapping."""
    norm = want.strip().replace("-", "_")
    return norm not in by and norm.lower() not in by and want.strip() not in known


def check_model_tags(manifests: list[tuple[str, dict]]) -> list[str]:
    errs: list[str] = []
    by, known = model_tag_index()
    for label, manifest in manifests:
        for e in manifest["languages"]:
            tag = e["lang"]
            if _passes_through(by, known, tag) and tag not in MODEL_TAG_PASSTHROUGH:
                errs.append(
                    f"{label}: bundle {tag!r} passes through model-tag resolution "
                    "unregistered; add it to langs.json or document an exception"
                )
    for tag, why in MODEL_TAG_PASSTHROUGH.items():
        if not _passes_through(by, known, tag):
            errs.append(
                f"stale MODEL_TAG_PASSTHROUGH entry {tag!r} ({why}): "
                "it now resolves; remove the exception"
            )
    return errs


# A bundle that was rebuilt smaller on purpose: the floor it may not fall
# below, and why. Anything else that shrinks fails the gate.
SHRUNK_ON_PURPOSE: dict[str, tuple[int, str]] = {
    "en-GB": (79_000, "rebuilt 2026-11-30 from British sources only (docs/english-accents.md); the old bundle "
                     "carried 93,155 American fallback rows under a British name"),
    "vi": (6_627, "rebuilt from kaikki's lowercased extraction of Wiktionary (was a mixed-case WikiPron scrape; "
                  "v0.7.0), then its 22,035 multi-word keys were dropped 2026-12-25 (28,662 -> 6,627): a key with "
                  "a space is never looked up one token at a time"),
    # 2026-12-25: the multi-word keys went from the staged lexicons (scripts/merge_sources.py); the rows each
    # bundle lost are named in its reason.
    "ka": (22_010, "2,637 multi-word keys dropped 2026-12-25 (24,647 -> 22,010)"),
    "hu": (66_254, "1,581 multi-word keys dropped 2026-12-25 (67,835 -> 66,254)"),
    "uk": (53_971, "1,238 multi-word keys dropped 2026-12-25 (55,209 -> 53,971)"),
    "ko": (34_098, "1,061 multi-word keys dropped 2026-12-25 (35,159 -> 34,098)"),
    "fin": (173_498, "512 multi-word keys dropped 2026-12-25 (174,010 -> 173,498)"),
    "lt": (25_432, "316 multi-word keys dropped 2026-12-25 (25,748 -> 25,432)"),
    "lv": (42_854, "28 multi-word keys dropped 2026-12-25 (42,882 -> 42,854)"),
    "isl": (15_592, "215 multi-word keys dropped 2026-12-25 (15,807 -> 15,592)"),
    "kk": (2_196, "63 multi-word keys dropped 2026-12-25 (2,259 -> 2,196)"),
    "ku": (2_291, "216 multi-word keys dropped 2026-12-25 (2,507 -> 2,291)"),
    "ne": (2_097, "38 multi-word keys dropped 2026-12-25 (2,135 -> 2,097)"),
}


def check_no_regression(candidate: dict, baseline: dict) -> list[str]:
    """PR rule: bundles only expand — no language disappears, no
    per-language entry count decreases. Entry *counts* may legitimately
    change when a dictionary is rebuilt from a better source; shrinking
    still flags loudly so it can only ever happen deliberately, and a
    deliberate one is written down in SHRUNK_ON_PURPOSE with its floor."""
    errs: list[str] = []
    base = {e["lang"]: e for e in baseline["languages"]}
    cand = {e["lang"]: e for e in candidate["languages"]}
    for lang, entry in base.items():
        if lang not in cand:
            errs.append(f"REGRESSION: bundle {lang!r} in baseline is gone")
        elif cand[lang]["entries"] < entry["entries"]:
            floor, why = SHRUNK_ON_PURPOSE.get(lang, (entry["entries"], ""))
            if cand[lang]["entries"] < floor:
                errs.append(
                    f"REGRESSION: {lang} shrank {entry['entries']} -> {cand[lang]['entries']}"
                    + (f", below the {floor:,} it may shrink to ({why})" if why else "")
                )
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dist", default="dist")
    ap.add_argument("--expanded",
                    help="directory holding expanded.json and its bundles "
                    "(default: dist/expanded-v2 if it has one, else dist "
                    "itself, where a release keeps them)")
    ap.add_argument("--skip-expanded", action="store_true",
                    help="skip the expanded-tier checks; says so")
    ap.add_argument("--baseline", help="published lexicons.json (path or URL) "
                    "to assert expand-only changes")
    args = ap.parse_args()
    dist = REPO / args.dist
    # the expanded tier sits in a subdirectory of a dev tree, or beside
    # lexicons.json in a release (GitHub and Hub assets are flat)
    exp_dir = REPO / args.expanded if args.expanded else None
    if exp_dir is None:
        for cand in (dist / "expanded-v2", dist):
            if (cand / "expanded.json").exists():
                exp_dir = cand
                break

    failures: list[str] = []
    base = json.loads((dist / "lexicons.json").read_text())
    has_expanded = not args.skip_expanded and exp_dir is not None
    if not has_expanded:
        why = "--skip-expanded" if args.skip_expanded else "no expanded.json in dist/expanded-v2 or dist"
        print(f"!! expanded tier NOT CHECKED ({why}); a release must carry it (docs/releasing.md)")
    expanded = json.loads((exp_dir / "expanded.json").read_text()) if has_expanded else None

    failures += check_manifest_schema(base)
    if has_expanded:
        failures += check_manifest_schema(expanded)
    errs, bundles = check_bundles(base, dist)
    failures += errs
    print(f"base manifest: {len(base['languages'])} languages, {bundles} bundles verified")
    if has_expanded:
        errs, exp_bundles = check_bundles(expanded, exp_dir)
        failures += errs
        print(f"expanded manifest: {len(expanded['languages'])} languages, {exp_bundles} bundles verified")
    failures += check_resolution(base, expanded)
    print(f"resolution table: {len(RESOLUTION)} base + "
          f"{len(EXPANDED_RESOLUTION)} expanded voices, {len(BLOCKED)} blocked")
    manifests = [("base", base)] + ([("expanded", expanded)] if has_expanded else [])
    failures += check_model_tags(manifests)
    print(f"model-tag resolution: "
          f"{sum(len(m['languages']) for _, m in manifests)} bundle tags, "
          f"{len(MODEL_TAG_PASSTHROUGH)} documented pass-throughs")
    common_words = bundles_common = 0
    for label, m in manifests:
        errs, n_words, n_bundles = check_common_words(m, dist if label == "base" else exp_dir)
        failures += errs
        common_words += n_words
        bundles_common += n_bundles
    print(f"common words: {common_words} words in {bundles_common} "
          f"bundle{'s' if bundles_common != 1 else ''} checked")

    if args.baseline:
        bl = args.baseline
        if bl.startswith("http"):
            import urllib.request
            with urllib.request.urlopen(bl, timeout=60) as r:
                baseline = json.load(r)
        else:
            baseline = json.loads(Path(bl).read_text())
        failures += check_no_regression(base, baseline)
        n_base = len(baseline["languages"])
        new_langs = sorted({e["lang"] for e in base["languages"]}
                           - {e["lang"] for e in baseline["languages"]})
        print(f"expand-only check vs baseline: {n_base} -> "
              f"{len(base['languages'])} languages (+{len(new_langs)}: "
              f"{', '.join(new_langs) or 'none'})")

    if failures:
        print(f"\nFAILURES ({len(failures)}):")
        for f in failures:
            print(" -", f)
        return 1
    print("\nrelease validation OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
