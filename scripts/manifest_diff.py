#!/usr/bin/env python3
"""What changed between two published manifests, for release notes.

  python3 manifest_diff.py OLD_LEXICONS.json NEW_LEXICONS.json [--out notes.md]

Prints bundles added, removed, grown and shrunk, with entry counts, and
the tags whose notation or content was rebuilt on purpose (SHRUNK_ON_PURPOSE
in validate_release.py).
"""
import argparse
import json
from pathlib import Path


def load(p):
    m = json.load(open(p, encoding="utf-8"))
    return {e["lang"]: e for e in m["languages"]}, m.get("version", "?")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old"); ap.add_argument("new"); ap.add_argument("--out")
    a = ap.parse_args()
    old, ov = load(a.old); new, nv = load(a.new)
    added = sorted(set(new) - set(old)); removed = sorted(set(old) - set(new))
    grown = sorted(((l, old[l]["entries"], new[l]["entries"]) for l in set(old) & set(new) if new[l]["entries"] > old[l]["entries"]), key=lambda x: -(x[2] - x[1]))
    shrunk = sorted(((l, old[l]["entries"], new[l]["entries"]) for l in set(old) & set(new) if new[l]["entries"] < old[l]["entries"]), key=lambda x: -(x[1] - x[2]))
    same = sum(1 for l in set(old) & set(new) if new[l]["entries"] == old[l]["entries"])
    lines = [f"from {ov} to {nv}: {len(old)} -> {len(new)} bundles; entries {sum(e['entries'] for e in old.values()):,} -> {sum(e['entries'] for e in new.values()):,}"]
    lines.append(f"added ({len(added)}): " + ", ".join(f"{l} {new[l]['entries']:,}" for l in added))
    lines.append(f"removed ({len(removed)}): " + (", ".join(f"{l} {old[l]['entries']:,}" for l in removed) or "none"))
    lines.append(f"grown ({len(grown)}): " + ", ".join(f"{l} {a:,}->{b:,}" for l, a, b in grown))
    lines.append(f"shrunk ({len(shrunk)}): " + (", ".join(f"{l} {a:,}->{b:,}" for l, a, b in shrunk) or "none"))
    lines.append(f"unchanged in size: {same}")
    text = "\n".join(lines); print(text)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
