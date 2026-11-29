#!/usr/bin/env python3
"""Fetch the coverage ledger's inputs into runs-coverage/ (git-ignored).

Every source is public and read-only; one or two plain GETs each. The
file names are the ones resolve_kaikki_iso.py and build_ledger.py read.
Refetch with this, then run scripts/build_coverage_ledger.py.

  wikipedia_total / wikipedia_native   the two Wikipedia speaker lists (API, parsed page text)
  kaikki_senses                        kaikki.org's dictionary index: language name -> senses
  iso639-3                             SIL's ISO 639-3 table and its macrolanguage table
  wikt_langs_raw                       Wiktionary's own language table (code, canonical and other names)
  build_tables                         the LANGUAGES and EXTRAS tables of build.py, read with ast
"""
from __future__ import annotations

import ast
import csv
import datetime as dt
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "runs-coverage"
UA = "voicegarden-lexicons coverage ledger (https://github.com/AACTools/voicegarden-lexicons)"


def get(url: str, params: dict | None = None) -> bytes:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def wikipedia(title: str) -> dict:
    # action=parse returns the rendered page; the ledger takes ISO codes from link targets.
    # The revision id has to be requested explicitly, to record which version was read.
    url = "https://en.wikipedia.org/w/api.php"
    return json.loads(get(url, {"action": "parse", "prop": "text|revid", "page": title, "format": "json", "formatversion": "2"}))


def kaikki_senses() -> dict:
    html = get("https://kaikki.org/dictionary/index.html").decode("utf-8", "replace")
    text = re.sub(r"<[^>]+>", " ", html)
    # one language per line: " Macedonian (76803 senses) ", " Yao (Africa) (573 senses) "
    # (a name may itself hold a bracketed word); anchored to the line so that
    # nothing can run across lines into the page's style block
    pairs = re.findall(r"^[ \t]*([^\s<].*?)[ \t]*\(([\d,]+)[ \t]+senses\)[ \t]*$", text, flags=re.M)
    return {name.strip(): int(n.replace(",", "")) for name, n in pairs}


def iso639_3() -> tuple[dict, bytes]:
    base = "https://iso639-3.sil.org/sites/iso639-3/files/downloads/"
    tab = get(base + "iso-639-3.tab").decode("utf-8")
    macro = get(base + "iso-639-3-macrolanguages.tab")
    table = {}
    for row in csv.DictReader(io.StringIO(tab), delimiter="\t"):
        table[row["Id"]] = {"part1": row["Part1"] or None, "part2b": row["Part2b"] or None,
                            "scope": row["Scope"], "type": row["Language_Type"], "name": row["Ref_Name"], "comment": row["Comment"]}
    return table, macro


def wikt_languages() -> str:
    data = json.loads(get("https://en.wiktionary.org/w/api.php", {
        "action": "expandtemplates", "text": "{{#invoke:list of languages, csv format|show}}",
        "prop": "wikitext", "format": "json", "formatversion": "2"}))
    return data["expandtemplates"]["wikitext"]


def build_tables() -> dict:
    tree = ast.parse((REPO / "build.py").read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        for t in targets:
            if isinstance(t, ast.Name) and t.id in ("LANGUAGES", "EXTRAS") and isinstance(node.value, ast.Dict):
                out[t.id] = ast.literal_eval(node.value)
    return out


def write_build_tables() -> None:
    """LANGUAGES and EXTRAS from build.py. Local and cheap, so the ledger
    re-reads them on every run: a bundle registered since the last fetch
    must show up without a refetch."""
    OUT.mkdir(parents=True, exist_ok=True)
    tables = build_tables()
    (OUT / "_build_tables.json").write_text(json.dumps(tables, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    (OUT / "_wiki_rendered.json").write_text(json.dumps(wikipedia("List of languages by total number of speakers"), ensure_ascii=False), encoding="utf-8")
    (OUT / "_wiki_native_rendered.json").write_text(json.dumps(wikipedia("List of languages by number of native speakers"), ensure_ascii=False), encoding="utf-8")
    senses = kaikki_senses()
    (OUT / "_kaikki_senses.json").write_text(json.dumps(senses, ensure_ascii=False, indent=0), encoding="utf-8")
    table, macro = iso639_3()
    (OUT / "_iso639-3.json").write_text(json.dumps(table, ensure_ascii=False, indent=0), encoding="utf-8")
    (OUT / "_iso639-3-macrolanguages.tab").write_bytes(macro)
    (OUT / "_wikt_langs_raw.txt").write_text(wikt_languages(), encoding="utf-8")
    write_build_tables()
    (OUT / "_sources.json").write_text(json.dumps({
        "fetched": today,
        "wikipedia": "https://en.wikipedia.org/w/api.php action=parse (two speaker lists)",
        "kaikki": "https://kaikki.org/dictionary/index.html",
        "iso6393": "https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab and iso-639-3-macrolanguages.tab",
        "wiktionary_language_table": "https://en.wiktionary.org/w/api.php action=expandtemplates {{#invoke:list of languages, csv format|show}}",
    }, indent=1), encoding="utf-8")
    print(f"fetched into {OUT}: {len(senses)} kaikki dictionaries, {len(table)} ISO 639-3 codes, "
          f"{len(tables.get('LANGUAGES', {}))} + {len(tables.get('EXTRAS', {}))} build.py tables")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
