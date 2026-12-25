#!/usr/bin/env python3
"""Write a release's expanded manifest from its base manifest.

  python3 scripts/make_expanded_manifest.py --base DIST/lexicons.json \\
      --previous expanded-v0.6.1.json --previous-bundles OLD/ \\
      --built DIR [--keep DIR] --out DIST

The Rust crate's expanded archive (`LexiconArchive::default_expanded`)
reads `expanded.json` from the latest release and fetches a bundle by the
tag of each entry, opening `<tag>.fst` inside it. A release must carry an
`expanded.json` or that archive stops working, and a tag cannot point at
another tag's bundle.

Since v0.7.0 the expanded tier carries no distilled rows: those of
expanded-v2 came from models three generations old (docs/distill-audit.md;
an issue tracks rebuilding the tier). For every tag of the previous
expanded manifest this writes an entry under that same tag, either

  - the base bundle of the same tag, where the base manifest has one
    (ara, dan, pol, ...: built into the base tier in v0.7.0), or
  - a bundle of its own from --built, a manifest written by
    `build.py --langs deu,eng-US,...` for the tags that are not a base
    bundle's name (deu, fra, swe, spa-LatAm, ...). The tarballs are
    copied beside the manifest.

With --previous-bundles, each own bundle is compared with the previous
release's bundle of that tag, row by row, and its note says what was
found: the same rows without the distilled ones, or what a rebuild kept,
changed, dropped and added. A rebuilt bundle without a note in build.py
saying why stops the script.

Where a tag has neither, the previously published expanded bundle is kept
unchanged from --keep, so nothing that resolved before stops resolving.
"""
import argparse
import json
import shutil
import tarfile
from pathlib import Path


def primary(tag):
    return (tag or "").replace("_", "-").split("-")[0].lower()


def rows(tgz):
    """A bundle's lexicon as word -> pronunciation, first row winning."""
    with tarfile.open(tgz) as t:
        d = {}
        for line in t.extractfile("lexicon.txt").read().decode("utf-8").splitlines():
            p = line.split("\t")
            if len(p) == 2:
                d.setdefault(p[0], p[1])
    return d


def against_previous(old_tgz, new_tgz):
    o, n = rows(old_tgz), rows(new_tgz)
    kept = set(o) & set(n)
    changed = sum(1 for w in kept if o[w] != n[w])
    return {"old": len(o), "new": len(n), "same": len(kept) - changed, "changed": changed,
            "gone": len(set(o) - kept), "added": len(set(n) - kept)}


def phones(tgz):
    """Every distinct token of a bundle's lexicon.txt, sorted: the manifest's `phones`
    (voicegarden-lexicons#19), for a bundle kept from a release built before the field."""
    with tarfile.open(tgz) as t:
        text = t.extractfile("lexicon.txt").read().decode("utf-8")
    found = set()
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 2:
            found.update(parts[1].split())
    return sorted(found)


def notice_note(tgz):
    """The `note:` lines of a bundle's NOTICE, where build.py records why a bundle is as it is."""
    with tarfile.open(tgz) as t:
        notice = t.extractfile("NOTICE").read().decode("utf-8")
    return " ".join(l[len("note: "):].strip() for l in notice.splitlines() if l.startswith("note: "))


def unchanged(measured):
    return bool(measured) and measured["changed"] == 0 and measured["added"] == 0


def own_note(measured, note):
    """What an own bundle holds, measured against the previous release's."""
    if unchanged(measured):
        if measured["gone"] == 0:
            return f"the same {measured['new']:,} dictionary rows as the previous release's bundle"
        return (f"the same {measured['new']:,} dictionary rows as the previous release's bundle, without its "
                f"{measured['gone']:,} rows distilled by the v2 models of expanded-v2")
    head = ""
    if measured:
        m = measured
        head = (f"rebuilt since the previous release's bundle ({m['old']:,} rows): {m['same']:,} words kept as "
                f"they were, {m['changed']:,} with another pronunciation, {m['gone']:,} gone, {m['added']:,} added. ")
    if not note:
        raise SystemExit("a bundle that is not the previous bundle minus its distilled rows needs a note "
                         "(EXTRAS[...][\"note\"] in build.py, written into its NOTICE) saying why")
    return head + note[:1].upper() + note[1:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="the release's lexicons.json")
    ap.add_argument("--previous", required=True, help="the previous release's expanded.json: the tags to answer")
    ap.add_argument("--previous-bundles",
                    help="the previous release's expanded tarballs: each own bundle is compared with its predecessor")
    ap.add_argument("--built", help="lexicons.json of the bundles built for the tags that are not a base bundle's name")
    ap.add_argument("--keep", help="directory holding the previous expanded bundles, for tags with nothing newer")
    ap.add_argument("--out", required=True, help="output directory: expanded.json, with the built bundles copied beside it")
    args = ap.parse_args()
    base = json.loads(Path(args.base).read_text(encoding="utf-8"))
    prev = json.loads(Path(args.previous).read_text(encoding="utf-8"))
    built_path = Path(args.built) if args.built else None
    built = json.loads(built_path.read_text(encoding="utf-8")) if built_path else {"languages": []}
    by_lang = {e["lang"]: e for e in base["languages"]}
    by_built = {e["lang"]: e for e in built["languages"]}
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    entries, shared, own, kept, copies = [], [], [], [], []
    for old in prev["languages"]:
        tag = old["lang"]
        if tag in by_lang:
            e = dict(by_lang[tag])
            e["note"] = "the base bundle under this tag: built from its sources like every other bundle, " \
                        "without the distilled rows of expanded-v2"
            entries.append(e); shared.append((tag, e["entries"]))
        elif tag in by_built:
            e = dict(by_built[tag])
            src, dst = built_path.parent / e["file"], out / e["file"]
            sibling = [b["lang"] for b in base["languages"] if primary(b.get("bcp47")) == primary(e.get("bcp47"))
                       and b["lang"] != tag]
            if sibling:
                e["same_as"] = sibling[0]
            prev_tgz = Path(args.previous_bundles) / old["file"] if args.previous_bundles else None
            # measured on the built bundle; nothing is copied until every entry is settled
            measured = against_previous(prev_tgz, src) if prev_tgz and prev_tgz.exists() else None
            e["note"] = own_note(measured, notice_note(src))
            copies.append((src, dst))
            entries.append(e); own.append((tag, e["entries"], measured, sibling[:1]))
        elif args.keep and (Path(args.keep) / old["file"]).exists():
            copies.append((Path(args.keep) / old["file"], out / old["file"]))
            e = dict(old)
            e.setdefault("phones", phones(Path(args.keep) / old["file"]))
            e["note"] = ("unchanged expanded-v2 bundle: nothing newer in this release, so the previous "
                                       "one (its staging lexicon and rows distilled by the v2 models, "
                                       "docs/distill-audit.md) is kept so that it keeps resolving")
            entries.append(e); kept.append((tag, old["entries"]))
        else:
            raise SystemExit(f"{tag}: not a base bundle's tag, nothing built for it (--built), nothing to keep (--keep)")
    for src, dst in copies:
        shutil.copy2(src, dst)
    unused = sorted(set(by_built) - {e["lang"] for e in entries})
    if unused:
        print(f"!! built but not in the previous expanded manifest, so not listed: {unused}")
    manifest = {"version": base["version"], "format": "voicegarden-lexicons-expanded/1",
                "base": "lexicons.json", "languages": entries}
    (out / "expanded.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"expanded.json: {len(entries)} tags = {len(shared)} base bundles + {len(own)} of their own"
          + (f" + {len(kept)} kept from the previous release" if kept else ""))
    for tag, n in shared:
        print(f"  {tag:<10} the base bundle of this tag, {n:,} entries")
    for tag, n, measured, sib in own:
        if unchanged(measured):
            what = (f"the same {measured['new']:,} rows as the previous release's bundle" if measured["gone"] == 0
                    else f"the rows of the previous bundle minus its {measured['gone']:,} distilled rows")
        elif measured:
            what = (f"rebuilt: {measured['same']:,} kept, {measured['changed']:,} changed, "
                    f"{measured['gone']:,} gone, {measured['added']:,} added")
        else:
            what = "not compared with the previous bundle"
        print(f"  {tag:<10} own bundle, {n:,} entries: {what}" + (f"; same language as base {sib[0]}" if sib else ""))
    for tag, n in kept:
        print(f"  {tag:<10} kept: the previous expanded bundle, {n:,} entries")


if __name__ == "__main__":
    main()
