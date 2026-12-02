#!/usr/bin/env python3
"""Fill the dataset card of a release from its manifest.

  python3 scripts/make_dataset_card.py --dist DIST --previous lexicons-v0.6.1.json \
      --release-url https://github.com/AACTools/voicegarden-lexicons/releases/tag/v0.7.0 \
      --out DIST/README.md

Reads docs/dataset-card.template.md and fills every {PLACEHOLDER} from the
manifest, so no number on the card is typed by hand. --script-extra holds
what changed beyond what the manifest shows (added bundles are counted
against --previous).
"""
import argparse
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dist", required=True); ap.add_argument("--previous"); ap.add_argument("--release-url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backfill", default="eng-US=0,eng-UK=0", help="lookup-only rows behind each English lexicon, as tag=count,...")
    ap.add_argument("--extra", default="", help="a dict of further placeholder=value pairs, as JSON")
    a = ap.parse_args()
    m = json.loads((Path(a.dist) / "lexicons.json").read_text(encoding="utf-8"))
    langs = sorted(m["languages"], key=lambda e: -e["entries"])
    by = {e["lang"]: e for e in m["languages"]}
    fill = {
        "VERSION": m["version"], "RELEASE_URL": a.release_url,
        "N_BUNDLES": f"{len(m['languages']):,}", "ENTRIES": f"{sum(e['entries'] for e in m['languages']):,}",
        "EN_ENTRIES": f"{by['en']['entries']:,}", "ENGB_ENTRIES": f"{by['en-GB']['entries']:,}",
    }
    for k, v in (json.loads(a.extra) if a.extra else {}).items(): fill[k] = v
    for pair in a.backfill.split(","):
        if "=" in pair:
            tag, n = pair.split("="); fill["BACKFILL_" + tag.split("-")[1].upper()] = f"{int(n):,}"
    if a.previous:
        old = json.loads(Path(a.previous).read_text(encoding="utf-8"))
        old_tags = {e["lang"] for e in old["languages"]}
        fill["ADDED_BUNDLES"] = f"{sum(1 for e in m['languages'] if e['lang'] not in old_tags):,}"
    # the expanded tier: which of its tags are a base bundle, which are its own
    exp_path = Path(a.dist) / "expanded.json"
    if exp_path.exists():
        exp = json.loads(exp_path.read_text(encoding="utf-8"))["languages"]
        own = [e["lang"] for e in exp if e["lang"] not in by]
        fill.update(N_EXPANDED=len(exp), N_SHARED=len(exp) - len(own), N_OWN=len(own),
                    OWN_SAMPLE=", ".join(f"`{t}`" for t in own[:3]))
    # the largest bundles, two columns
    top = langs[:20]; half = (len(top) + 1) // 2
    rows = ["| Bundle | Entries | | Bundle | Entries |", "|---|---|---|---|---|"]
    for i in range(half):
        l = top[i]; r = top[i + half] if i + half < len(top) else None
        rows.append(f"| `{l['lang']}` | {l['entries']:,} | | " + (f"`{r['lang']}` | {r['entries']:,} |" if r else "|"))
    fill["LARGEST_TABLE"] = "\n".join(rows)
    text = (REPO / "docs/dataset-card.template.md").read_text(encoding="utf-8")
    # language codes for the card's metadata: the primary subtags that are two letters
    codes = sorted({e["bcp47"].split("-")[0] for e in m["languages"] if re.fullmatch(r"[a-z]{2}", e["bcp47"].split("-")[0])})
    text = text.replace("multilinguality: multilingual\n", "multilinguality: multilingual\nlanguage:\n" + "".join(f"  - {c}\n" for c in codes), 1)
    left = sorted(set(re.findall(r"\{([A-Z_0-9]+)\}", text)) - set(fill))
    if left:
        raise SystemExit(f"placeholders without a value: {left}")
    for k, v in fill.items(): text = text.replace("{" + k + "}", str(v))
    Path(a.out).write_text(text, encoding="utf-8")
    print(f"wrote {a.out}: {fill['N_BUNDLES']} bundles, {fill['ENTRIES']} entries, version {fill['VERSION']}; {len(codes)} two-letter language codes in the metadata")


if __name__ == "__main__":
    main()
