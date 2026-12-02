#!/usr/bin/env python3
"""Publish a built release to the Hub dataset, and verify it.

  python3 scripts/hub_upload.py DIST vX.Y.Z              upload, tag, verify
  python3 scripts/hub_upload.py DIST vX.Y.Z --verify-only

The dataset willwade/floravox-lexicons holds exactly the files of a
GitHub release: README.md (the dataset card, from
scripts/make_dataset_card.py), lexicons.json, expanded.json and the
bundles they list, flat, with the same hashes. This refuses anything
else in DIST, then uploads, tags the commit, downloads the tag again and
compares every file's SHA-256 with DIST. --verify-only does just the last
step, for a release that is already up.
"""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download

REPO_ID = "willwade/floravox-lexicons"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def release_files(dist):
    """The files of DIST, after checking they are exactly a release."""
    for name in ("lexicons.json", "expanded.json", "README.md"):
        if not (dist / name).is_file():
            raise SystemExit(f"{dist}: no {name}: a release carries both manifests and its card")
    if any(p.is_symlink() or not p.is_file() for p in dist.iterdir()):
        raise SystemExit(f"{dist}: a release is flat files, no directories or symlinks")
    base = json.loads((dist / "lexicons.json").read_text(encoding="utf-8"))
    expanded = json.loads((dist / "expanded.json").read_text(encoding="utf-8"))
    want = {"README.md", "lexicons.json", "expanded.json"}
    want |= {e["file"] for e in base["languages"]} | {e["file"] for e in expanded["languages"]}
    have = {p.name for p in dist.iterdir()}
    if have != want:
        raise SystemExit(f"{dist}: extra {sorted(have - want)}, missing {sorted(want - have)}")
    for e in base["languages"] + expanded["languages"]:
        if sha256(dist / e["file"]) != e["sha256"] or (dist / e["file"]).stat().st_size != e["size_bytes"]:
            raise SystemExit(f"{e['file']}: not the bundle its manifest entry describes")
    return base, expanded, have


def verify(dist, tag, files):
    """Download the tag again and compare every file with DIST."""
    cache = Path(os.environ.get("TMPDIR", "/tmp")) / "voicegarden-hub-verify"
    shutil.rmtree(cache, ignore_errors=True)
    try:
        got_dir = snapshot_download(REPO_ID, repo_type="dataset", revision=tag, cache_dir=str(cache))
        got = {os.path.relpath(os.path.join(d, f), got_dir)
               for d, _, fs in os.walk(got_dir) for f in fs if not f.startswith(".")}
        if got != files:
            raise SystemExit(f"the tag holds other files: extra {sorted(got - files)}, missing {sorted(files - got)}")
        bad = [f for f in sorted(files) if sha256(Path(got_dir) / f) != sha256(dist / f)]
        if bad:
            raise SystemExit(f"differ from the release: {bad}")
    finally:
        shutil.rmtree(cache, ignore_errors=True)
    print(f"verified: tag {tag} holds all {len(files)} files of the release, byte for byte")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dist"); ap.add_argument("tag")
    ap.add_argument("--verify-only", action="store_true")
    a = ap.parse_args()
    dist = Path(a.dist).resolve()
    base, expanded, files = release_files(dist)
    if base["version"] != a.tag or expanded["version"] != a.tag:
        raise SystemExit(f"the manifests are {base['version']} and {expanded['version']}, not {a.tag}")
    size = sum((dist / f).stat().st_size for f in files)
    entries = sum(e["entries"] for e in base["languages"])
    print(f"{dist}: {len(files)} files, {size / 1e6:.0f} MB, {len(base['languages'])} bundles, {entries:,} entries, "
          f"every bundle as its manifest entry says")
    api = HfApi()
    if not a.verify_only:
        api.create_repo(REPO_ID, repo_type="dataset", private=False, exist_ok=True)
        api.upload_folder(repo_id=REPO_ID, repo_type="dataset", folder_path=str(dist), path_in_repo="",
                          allow_patterns=["*.tar.gz", "*.json", "README.md"],
                          commit_message=f"{a.tag}: {len(base['languages'])} bundles, {entries:,} entries")
        api.create_tag(REPO_ID, repo_type="dataset", tag=a.tag, exist_ok=True,
                       tag_message=f"{a.tag}: {len(base['languages'])} bundles, {entries:,} entries")
        print(f"uploaded and tagged {a.tag}; main is at {api.dataset_info(REPO_ID).sha[:10]}")
    tag_commit = api.dataset_info(REPO_ID, revision=a.tag).sha
    if not a.verify_only and tag_commit != api.dataset_info(REPO_ID).sha:
        raise SystemExit(f"tag {a.tag} is at {tag_commit[:10]}, main at {api.dataset_info(REPO_ID).sha[:10]}")
    verify(dist, a.tag, files)


if __name__ == "__main__":
    main()
