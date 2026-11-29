#!/usr/bin/env python3
"""Resolve kaikki.org dictionary names -> ISO 639-3 codes.

Sources (all read-only, fetched 2026-11-29):
  * _kaikki_senses.json            - kaikki dictionary index (name -> senses)
  * _wikt_langs_raw.txt            - Wiktionary "Module:list of languages, csv format", obtained through the
                                     en.wiktionary API (action=expandtemplates of {{#invoke:list of languages, csv format|show}}):
                                     the authoritative Wiktionary table of language code -> canonical name + other names.
                                     This is the table kaikki's own language names come from. Deleted after use.
  * _iso639-3.json                 - SIL ISO 639-3 tab (Part1 -> Id for 2-letter Wiktionary codes)
Falls back to curated aliases, then SIL names. Writes ONLY _kaikki_iso.json.
"""
import csv
import html as H
import json
import re
import unicodedata
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / 'runs-coverage'
kaikki = json.load(open(OUT / '_kaikki_senses.json'))
iso = json.load(open(OUT / '_iso639-3.json'))
part1_to_id = {v['part1']: k for k, v in iso.items() if v.get('part1')}

# --- Wiktionary language table -------------------------------------------------
raw = (OUT / '_wikt_langs_raw.txt').read_text(encoding='utf-8')
raw = raw.removeprefix('<pre>\n').removesuffix('</pre>')
name_to_codes, canon_index, other_index, code_to_names = {}, {}, {}, {}
for row in csv.reader(raw.splitlines(), delimiter=';'):
    if len(row) < 10 or row[0] == 'line':
        continue
    code, canon = row[1], row[2]
    others = [x.strip() for x in row[-2].split(',')] if row[-2] else []
    code_to_names[code] = [canon] + others
    canon_index.setdefault(canon.lower(), code)
    for n in others:
        if n:
            other_index.setdefault(n.lower(), []).append(code)
for n, c in canon_index.items():
    name_to_codes.setdefault(n, []).append(c)
for n, cs in other_index.items():
    for c in cs:
        if c not in name_to_codes.setdefault(n, []):
            name_to_codes[n].append(c)


def norm(s):
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '', s.lower())


norm_index = {}
for n, cs in name_to_codes.items():
    norm_index.setdefault(norm(n), []).append(cs)

# --- curated fallbacks (kaikki name -> Wiktionary/ISO code) ---------------------
CURATED = {
    'all languages combined': None, 'translingual': 'mul',
}


def to_iso3(code):
    """Wiktionary code -> ISO 639-3 (or the raw code when it is Wiktionary-only)."""
    if code in part1_to_id:
        return part1_to_id[code], 'part1'
    if re.fullmatch(r'[a-z]{3}', code):
        return code, ('iso639-3' if code in iso else 'three-letter code not in SIL tab')
    return code, 'wiktionary-only code'


result = {}
for raw_name, senses in kaikki.items():
    if raw_name == 'All languages combined':
        continue
    name = H.unescape(raw_name)  # kaikki index HTML-escapes apostrophes (S&#x27;gaw Karen)
    key = name.lower()
    codes, method = [], None
    if key in CURATED:
        codes = [CURATED[key]] if CURATED[key] else []
        method = 'curated' if codes else 'excluded'
    if not codes and key in canon_index:
        codes, method = [canon_index[key]], 'wiktionary-language-table (canonical name)'
    if not codes and key in name_to_codes:
        codes, method = list(dict.fromkeys(name_to_codes[key])), 'wiktionary-language-table (other name)'
    if not codes and norm(name) in norm_index:
        merged = [c for cs in norm_index[norm(name)] for c in cs]
        codes, method = list(dict.fromkeys(merged)), 'wiktionary-language-table (normalized)'
    if not codes:
        codes, method = [], 'unresolved'
    iso3 = []
    for c in codes:
        i, how = to_iso3(c)
        iso3.append(dict(code=i, wiktionary_code=c, kind=how, sil_name=iso.get(i, {}).get('name')))
    result[name] = dict(senses=senses, iso3=iso3, method=method)

json.dump(result, open(OUT / '_kaikki_iso.json', 'w'), indent=0, ensure_ascii=False)
(OUT / '_wikt_langs_raw.txt').unlink(missing_ok=True)

from collections import Counter
print('kaikki dictionaries:', len(result))
print('methods:', Counter(v['method'] for v in result.values()))
print('iso3 kinds:', Counter(i['kind'] for v in result.values() for i in v['iso3']))
print('multi-code names:', [(n, [i['code'] for i in v['iso3']]) for n, v in result.items() if len(v['iso3']) > 1][:40])
print('unresolved:', [n for n, v in result.items() if v['method'] == 'unresolved'])
print('wiktionary-only / non-SIL codes:', [(n, v['iso3']) for n, v in result.items() if any(i['kind'].startswith(('wiktionary-only', 'three')) for i in v['iso3'])][:60])
for probe in ['Chinese', 'Mandarin', 'Cantonese', 'Arabic', 'Swahili', 'Persian', 'Malay', 'Norwegian', 'Norwegian Bokmål', 'Serbo-Croatian', 'Northern Kurdish', 'Central Kurdish', 'Alemannic German', 'Quechua', 'Punjabi', 'Egyptian Arabic', 'North Levantine Arabic', 'Dutch', 'German', 'Macedonian', 'Bulgarian']:
    print(f'  {probe:26s} -> {result.get(probe, {}).get("iso3")} ({result.get(probe, {}).get("method")})')
print('size:', (OUT / '_kaikki_iso.json').stat().st_size, 'bytes')
