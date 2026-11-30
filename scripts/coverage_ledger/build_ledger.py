#!/usr/bin/env python3
"""Build the coverage ledger for voicegarden-lexicons (v2: speakers + harvestable universe + archive).

READ-ONLY with respect to the repo: reads corpus/meta.json, build.py (parsed with ast, never executed),
scripts/audit_voice_tokens.py (ast), langs.json (re-read every run), audit/vocabulary-scoping.json and
staging/ listings. Writes runs-coverage/coverage-ledger.{json,md}
(scripts/build_coverage_ledger.py copies the JSON to audit/coverage-ledger.json).

Inputs cached in this directory (see sources in the output JSON):
  _wiki_rendered.json         Wikipedia "List of languages by total number of speakers" (action=parse)
  _wiki_native_rendered.json  Wikipedia "List of languages by number of native speakers" (action=parse)
  _kaikki_senses.json         kaikki.org dictionary index (name -> senses)
  _kaikki_iso.json            kaikki name -> ISO 639-3 (resolved against Wiktionary's language table, see resolve_kaikki_iso.py)
  _iso639-3.json              SIL ISO 639-3 tab
  _iso639-3-macrolanguages.tab  SIL macrolanguage table (M_Id, I_Id)
"""
import ast
import html as H
import json
import os
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / 'runs-coverage'
import datetime as _dt
HEAD_COMMIT = __import__('subprocess').run(['git', '-C', str(REPO), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'unknown'
TODAY = _dt.date.today().isoformat()
HARVEST_MIN_SENSES = 500
THIN_SENSES = 5000
THIN_L1_M = 10

# ----------------------------------------------------------------------------
# 1. Repo facts
# ----------------------------------------------------------------------------
meta = json.load(open(REPO / 'corpus/meta.json'))
per_lang = meta['per_language']
langs_json = json.load(open(REPO / 'langs.json'))['languages']
build_tables = json.load(open(OUT / '_build_tables.json'))
LANGUAGES, EXTRAS = build_tables['LANGUAGES'], build_tables['EXTRAS']


def literal_assign(path, name):
    for node in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit(f'{name} not found in {path}')


AUDITS = literal_assign(REPO / 'scripts/audit_voice_tokens.py', 'AUDITS')
audits_by_folder = {}
for f, tup in AUDITS.items():
    audits_by_folder.setdefault(f.split('/')[1], []).append((f, tup[0], tup[1]))
staging = {p.name: sorted(os.listdir(p)) for p in (REPO / 'staging').iterdir() if p.is_dir()}
vscope = {}
if (REPO / 'audit/vocabulary-scoping.json').exists():
    for e in json.load(open(REPO / 'audit/vocabulary-scoping.json')):
        vscope[e['lang']] = e

iso = json.load(open(OUT / '_iso639-3.json'))
for c, n in (('ajp', 'South Levantine Arabic'), ('yol', 'Yola'), ('pra', 'Prakrit'), ('tpw', 'Old Tupi')):
    iso.setdefault(c, dict(part1=None, part2b=None, scope='I', type='L', name=n, comment='not in downloaded SIL tab'))
macro_of = {}  # individual language -> macrolanguage
for line in (OUT / '_iso639-3-macrolanguages.tab').read_text().splitlines()[1:]:
    p = line.split('\t')
    if len(p) >= 2 and p[1]:
        macro_of[p[1]] = p[0]

kaikki = json.load(open(OUT / '_kaikki_senses.json'))
kaikki_iso = json.load(open(OUT / '_kaikki_iso.json'))
kaikki_iso['Hamer-Banna'] = dict(senses=kaikki_iso['Hamer-Banna']['senses'], method='curated (ISO 639-3 amf)',
                                 iso3=[dict(code='amf', wiktionary_code='amf', kind='iso639-3', sil_name=None)])
kaikki_min = min(v for k, v in kaikki.items() if k != 'All languages combined')
kaikki_n = len(kaikki) - 1


TYPE_NAMES = {'L': 'living', 'A': 'ancient', 'C': 'constructed', 'E': 'extinct', 'H': 'historical'}


def clean(cell):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', cell))).strip()


def num(cell):
    t = clean(cell)
    if t in ('—', 'N/a', ''):
        return None
    if t.startswith('<'):
        try:
            return float(t[1:].replace(',', ''))
        except ValueError:
            return None
    m = re.match(r'^([\d,.]+)', t)
    return float(m.group(1).replace(',', '')) if m else None


def pretty(sil_name):
    return re.sub(r'\s*\((?:ca\. )?[^)]*\d[^)]*\)', '', sil_name).replace(' (macrolanguage)', '').strip()


# ----------------------------------------------------------------------------
# 2. Wikipedia lists (one API request each)
# ----------------------------------------------------------------------------
def first_table(path):
    j = json.load(open(path))
    return j['parse']['revid'], re.findall(r'<table[^>]*>.*?</table>', j['parse']['text'], flags=re.S)[0]


REVID_TOTAL, t = first_table(OUT / '_wiki_rendered.json')
wiki_total = []
for r in re.findall(r'<tr[^>]*>(.*?)</tr>', t, flags=re.S)[2:]:
    cells = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, flags=re.S)
    if len(cells) != 7:
        continue
    m = re.search(r'ISO_639:([a-z]{3})', cells[0])
    short = re.sub(r'\s*\[[a-z]\]\s*', '', clean(re.split(r'<br\s*/?>', cells[0])[0])).strip()
    wiki_total.append(dict(name=short, iso3=m.group(1) if m else None, wikipedia_name=clean(cells[0]),
                           l1=num(cells[3]), l2=num(cells[4]), total=num(cells[5]), un_official=clean(cells[6]) or None))
assert len(wiki_total) == 38, len(wiki_total)

REVID_NATIVE, t = first_table(OUT / '_wiki_native_rendered.json')
wiki_native, rank = [], 0
for r in re.findall(r'<tr[^>]*>(.*?)</tr>', t, flags=re.S)[1:]:
    cells = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, flags=re.S)
    if len(cells) != 4 or num(cells[1]) is None:
        continue
    rank += 1
    m = re.search(r'ISO_639:([a-z]{3})', cells[0])
    iso3 = m.group(1) if m else None
    note = None
    if iso3 is None:  # the Punjabi row links to "Punjabi language", which covers both scripts/varieties
        iso3, note = 'pan', ('row has no ISO_639 link (links to "Punjabi language", which covers Eastern pan and '
                             'Western pnb); assigned pan - a guess')
    wiki_native.append(dict(name=clean(cells[0]), iso3=iso3, wikipedia_name=clean(cells[0]), rank=rank,
                            l1=num(cells[1]), family=clean(cells[2]), branch=clean(cells[3]), note=note))
assert len(wiki_native) == 29, len(wiki_native)

# ----------------------------------------------------------------------------
# 3. Corpus-side lookups
# ----------------------------------------------------------------------------
base_tags = {}
for tag, rows in per_lang.items():
    base = tag.split('-')[0]
    if tag == base:
        base_tags.setdefault(base, {})['base'] = rows
    else:
        base_tags.setdefault(base, {}).setdefault('variants', {})[tag] = rows
alias_to_tag = {a.lower(): tag for tag, v in langs_json.items() for a in v.get('aliases', [])}

ISO1_TO_TAG = {'ca': 'cat', 'cs': 'ces', 'de': 'deu', 'en': 'eng', 'es': 'spa', 'fa': 'fas', 'fr': 'fra',
               'pt': 'por', 'ru': 'rus', 'sv': 'swe', 'sw': 'swa'}
BUNDLES_FOR_TAG = {}
for bid, b in LANGUAGES.items():
    if b is not None:
        BUNDLES_FOR_TAG.setdefault(ISO1_TO_TAG.get(bid, bid), []).append((bid, b.get('bcp47'), 'LANGUAGES'))
for bid, x in EXTRAS.items():
    if x.get('kind') == 'cmudict':
        BUNDLES_FOR_TAG.setdefault('eng-US', []).append((bid, x.get('bcp47'), 'EXTRAS'))   # CMUdict is American
        continue
    # a staged bundle belongs to the tag of its folder: en to eng-US, en-GB to eng-UK
    BUNDLES_FOR_TAG.setdefault(x['path'].split('/')[1], []).append((bid, x.get('bcp47'), 'EXTRAS'))
PUBLISHED_FROM = {bid: f'staging/{bid}/gruut.tsv' for bid, b in LANGUAGES.items() if b is not None}

# individual-language code -> macrolanguage corpus tag whose staged data really is that variety.
# Every other individual-under-macro relation is reported but NOT counted (see resolve_corpus).
MACRO_ACCEPT = {
    ('swh', 'swa'): 'Swahili: corpus swa (gruut-lang-sw / kaikki "Swahili") is coastal/standard Swahili = swh.',
    ('pes', 'fas'): 'Persian: corpus fas (gruut-lang-fa / wikipron fas) is Iranian Persian = pes; Dari (prs) is not covered.',
    ('arb', 'ara'): 'Arabic: corpus ara is MSA (wikipron ara); dialects arz/apc/apd/acw/ary are separate codes.',
    ('zsm', 'msa'): 'Malay: corpus msa (wikipron msa) is Standard Malay = zsm; Indonesian is separate (ind, in corpus).',
}
WIKI_NOTES = {
    'pnb': 'Western Punjabi (pnb, Shahmukhi script) is a different ISO code and script from corpus tag pan (Eastern Punjabi, Gurmukhi, 1,360 rows); not mapped. The native-speakers list gives Punjabi overall as 125M L1. Wiktionary has one shared "Punjabi" (pan) dictionary of 17,797 senses that also contains Shahmukhi entries.',
    'apc': 'North Levantine Arabic (apc) differs from corpus tag ajp (South Levantine Arabic, 2,513 rows).',
    'apd': 'Sudanese Arabic (apd) has no related code in the corpus.',
    'arz': 'Egyptian Arabic (arz) has no related code in the corpus.',
}


def resolve_corpus(code):
    """ISO 639-3 -> (corpus tag or None, confidence, note, related corpus tags)."""
    if not code:
        return None, 'high', 'no ISO 639-3 code (Wiktionary-only language code)', {}
    if code in base_tags:
        return code, 'high', None, {}
    aliased = alias_to_tag.get(code.lower()) if code else None
    if aliased in base_tags:
        return aliased, 'high', f"via langs.json alias of '{aliased}'", {}
    M = macro_of.get(code)
    if M in base_tags:
        if (code, M) in MACRO_ACCEPT:
            return M, 'high', f'individual language under macrolanguage {M} (corpus tag). ' + MACRO_ACCEPT[(code, M)], {}
        rel = {t: base_tags[t]['base'] for t in base_tags if macro_of.get(t) == M or t == M}
        return None, 'high', (f'individual language under macrolanguage {M}, which IS in corpus, but the corpus {M} data is a '
                              f'different variety - NOT counted. Related corpus tags: {rel}'), rel
    members = {t: base_tags[t]['base'] for t in base_tags if macro_of.get(t) == code}
    if members:
        best = max(members, key=members.get)
        return best, 'guess', (f'{code} is a macrolanguage; mapped to its largest corpus member {best} '
                               f'(guess). Members in corpus: {members}'), members
    return None, 'high', None, {}


def source_notes(folder):
    if folder not in staging:
        return 'none', []
    files = staging[folder]
    parts = []
    if 'voxcommunis.tsv' in files: parts.append('voxcommunis')
    if 'cv-fill.tsv' in files: parts.append('cv-alignment')
    if any(f in files for f in ('wikipron.tsv', 'wikipron.folded.tsv', 'wikipron-cyrl.tsv')): parts.append('wikipron')
    if any(f in files for f in ('kaikki.tsv', 'kaikki.folded.tsv', 'lexicon.tsv')): parts.append('kaikki')
    if 'manual.tsv' in files: parts.append('manual')
    if 'unihan.tsv' in files: parts.append('unihan')
    if 'cedict.tsv' in files: parts.append('cedict')
    if 'cccanto.tsv' in files: parts.append('cccanto')
    if any(f in files for f in ('gruut.tsv', 'gruut_us.tsv')): parts.append('gruut')
    ms = (REPO / 'staging' / folder / 'merge-strategy.txt').read_text(errors='replace').strip().splitlines()[0] if 'merge-strategy.txt' in files else ''
    if not parts:
        if 'gruut only' in ms:
            return 'gruut only (staged for the corpus 2026-11-29 by scripts/stage_gruut_only.py; bundle is built from gruut.tsv)', ['gruut']
        return 'derived variant split (merged.tsv only)', []
    return '+'.join(parts), parts


# ----------------------------------------------------------------------------
# 4. Assemble records: corpus (A) + Wikipedia (B) + kaikki (C)
# ----------------------------------------------------------------------------
records = {}


def ensure(code, name=None, origin=None):
    key = code if code else f'kaikki:{name}'
    if key not in records:
        records[key] = dict(
            key=key, name=name, iso3=code, iso1=iso.get(code, {}).get('part1') if code else None,
            origins=[], wiktionary_code=None, code_status=('iso639-3' if code else 'wiktionary-only'),
            wiki_total=None, wiki_native=None, kaikki_dictionaries=[])
    r = records[key]
    if origin and origin not in r['origins']:
        r['origins'].append(origin)
    if code and not r['iso1'] and code in langs_json and len(langs_json[code].get('bcp47', '')) == 2:
        r['iso1'] = langs_json[code]['bcp47']
    return r


for c in sorted(base_tags):
    ensure(c, pretty(iso.get(c, {}).get('name') or c), 'corpus')
for w in wiki_total:
    ensure(w['iso3'], w['name'], 'wikipedia-total').update(wiki_total=w)
for w in wiki_native:
    ensure(w['iso3'], w['name'], 'wikipedia-native').update(wiki_native=w)
for kname, info in kaikki_iso.items():
    if info['senses'] < HARVEST_MIN_SENSES:
        continue
    i = info['iso3'][0]
    if i['kind'] == 'wiktionary-only code':
        r = ensure(None, kname, 'kaikki')
        r.update(wiktionary_code=i['code'], code_status='wiktionary-only')
    else:
        r = ensure(i['code'], kname, 'kaikki')
        if not r['wiktionary_code']:
            r['wiktionary_code'] = i['wiktionary_code']
        r['code_status'] = 'iso639-3'
    r['kaikki_dictionaries'].append(dict(name=kname, senses=info['senses'], method=info['method']))

# finalize each record
out = []
for key, r in records.items():
    code = r['iso3']
    wt, wn = r['wiki_total'], r['wiki_native']
    on_wiki = bool(wt or wn)
    tag, conf, why, related = resolve_corpus(code)
    if wn and wn.get('note'):
        conf = 'guess'  # ISO code itself was assigned by us (row has no ISO link)
    in_corpus = tag is not None
    variants = dict(base_tags.get(tag, {}).get('variants', {})) if in_corpus else {}
    rows = base_tags[tag]['base'] if in_corpus else None
    rows_all = rows + sum(variants.values()) if in_corpus else None
    folders = ([tag] + [v for v in variants if v in staging]) if in_corpus else []
    bundles, seen = [], set()
    for t in ([tag] + list(variants)) if in_corpus else []:
        for b in BUNDLES_FOR_TAG.get(t, []):
            if b[0] not in seen:
                seen.add(b[0]); bundles.append(b)
    bf = set()
    for b in bundles:
        for x in EXTRAS.values():
            p = x.get('path')
            if p and p.startswith('staging/' + b[0] + '/'):
                bf.add(p.split('/')[1])
        if b[0] in PUBLISHED_FROM:
            bf.add(b[0])
    folder_main = tag if in_corpus and tag in staging else None
    # a language can be harvested, even published as a bundle, and still be
    # waiting for the next corpus rebuild: that state went unnoticed for
    # four languages once, so it has a status of its own
    # what staging holds now, against the rows the corpus was built from:
    # a lexicon can grow after a corpus (the Chinese readings did), and
    # the models then lack the difference until the next rebuild
    staged, staged_rows = False, None
    if in_corpus and folder_main:
        staged_lex = REPO / 'staging' / folder_main / 'merged.tsv'
        staged_rows = sum(1 for _ in staged_lex.open(encoding='utf-8')) if staged_lex.exists() else None
    if not in_corpus and code:
        staged_lex = REPO / 'staging' / code / 'merged.tsv'
        staged = staged_lex.exists()
        staged_rows = sum(1 for _ in staged_lex.open(encoding='utf-8')) if staged else None
        for b in BUNDLES_FOR_TAG.get(code, []):
            if b[0] not in seen:
                seen.add(b[0])
                bundles.append(b)
    pub_from = next((PUBLISHED_FROM[b[0]] for b in bundles if b[0] in PUBLISHED_FROM), None)
    notes, src_parts = source_notes(folder_main) if folder_main else ('none', [])
    var_notes = {v: source_notes(v)[0] for v in variants if v in staging}
    voices, voice_files = [], {}
    for f in folders + sorted(bf):
        for path, voice, doc in audits_by_folder.get(f, []):
            voice_files[path] = dict(voice=voice, documented_drop_pct=doc)
            if voice not in voices:
                voices.append(voice)
    # kaikki senses: own dictionaries; macrolanguage-aliased Wikipedia codes borrow the macro dictionary
    kdicts = list(r['kaikki_dictionaries'])
    k_note = None
    M = macro_of.get(code) if code else None
    if not kdicts and (code, M) in MACRO_ACCEPT and M in records and records[M]['kaikki_dictionaries']:
        kdicts = records[M]['kaikki_dictionaries']
        k_note = f"counted via the macrolanguage dictionary '{kdicts[0]['name']}' ({M})"
    k_entries = sum(d['senses'] for d in kdicts) or None
    parent = None
    if not kdicts and M and M in records and records[M]['kaikki_dictionaries']:
        parent = records[M]['kaikki_dictionaries']
    if kdicts is r['kaikki_dictionaries'] and M and M != code and M in records and records[M]['kaikki_dictionaries'] and not (code, M) in MACRO_ACCEPT:
        parent = records[M]['kaikki_dictionaries']
    l1 = wn['l1'] if wn and wn['l1'] is not None else (wt['l1'] if wt else None)
    l1_src = ('native-speakers list' if wn and wn['l1'] is not None else ('total-speakers list' if wt else None))
    vs = vscope.get(bundles[0][0]) if bundles else None
    published = all((REPO / 'dist' / f'{b[0]}.tar.gz').exists() for b in bundles) if bundles else False
    status = ('in corpus' if in_corpus else 'published only' if bundles
              else 'staged, not published' if staged else 'absent')
    tier = ('speakers' if on_wiki else 'archive' if in_corpus
            else 'staged' if (bundles or staged) else 'harvestable')
    thin = bool(l1 is not None and l1 >= THIN_L1_M and (k_entries or 0) < THIN_SENSES)
    note_parts = []
    if why: note_parts.append(why)
    if wn and wn.get('note'): note_parts.append(wn['note'])
    if code in WIKI_NOTES: note_parts.append(WIKI_NOTES[code])
    if var_notes: note_parts.append('variant tags: ' + '; '.join(f'{k} = {v}' for k, v in var_notes.items()))
    if code == 'eng': note_parts.append('corpus has eng, eng-US and eng-UK; bundles en (gruut), en-cmudict and en-GB')
    if code == 'arb': note_parts.append('L1 = 0 on the total-speakers list (no native speakers, L2 335M)')
    if code == 'pnb': note_parts.append('L1 not given on the total-speakers list; counted in >=10M lists via its Total (90M)')
    if in_corpus and code in ('rus', 'ces', 'cat', 'swa'):
        note_parts.append(f'formerly "published only": staged for the corpus on 2026-11-29 (commit 2249a96, scripts/stage_gruut_only.py) and now in corpus/meta.json')
    if not code and r['wiktionary_code']:
        pre = r['wiktionary_code'].split('-')[0]
        note_parts.append('Wiktionary-only language code, no ISO 639-3 equivalent' + (f'; its family code {pre} matches corpus tag {pre} (variety of a corpus language)' if pre in base_tags else ''))
    if not kdicts and code and code in set(macro_of.values()):
        mem = [f"{i['iso3'][0]['code']} '{n}' ({i['senses']:,})" for n, i in kaikki_iso.items()
               if i['iso3'] and i['iso3'][0]['code'] != code and macro_of.get(i['iso3'][0]['code']) == code]
        if mem:
            k_note = (k_note or '') + f'; macrolanguage with no own dictionary, member dictionaries: {", ".join(mem)}'
    if r['wiktionary_code'] == 'mul' or r['name'] == 'Translingual':
        note_parts.append('Translingual is not a language (symbols, taxonomic names, letter names) - no pronunciation lexicon can be harvested')
    if not kdicts:
        k_note = k_note or ('not in the kaikki index (<~500 senses or no dictionary)')
        if M and M in records and records[M]['kaikki_dictionaries']:
            k_note += f"; readings may exist inside the macrolanguage dictionary '{records[M]['kaikki_dictionaries'][0]['name']}'"
    name = r['name']
    if on_wiki:
        name = (wn or wt)['name']
    elif 'corpus' not in r['origins'] and kdicts:
        name = kdicts[0]['name']
    out.append(dict(
        name=name, iso3=code, iso1=r['iso1'], wiktionary_code=r['wiktionary_code'], code_status=r['code_status'],
        language_type=(('translingual (not a language)' if r['wiktionary_code'] == 'mul' else TYPE_NAMES.get(iso.get(code, {}).get('type'), None)) if code else 'proto-language / Wiktionary-only code'),
        l1_speakers_m=l1, l1_source=l1_src, l2_speakers_m=wt['l2'] if wt else None,
        total_speakers_m=wt['total'] if wt else None,
        on_wikipedia_lists=(('total-speakers list' if wt else '') + (', ' if wt and wn else '') + ('native-speakers list' if wn else '') or None),
        wikipedia_total_table=({k: wt[k] for k in ('name', 'l1', 'l2', 'total')} if wt else None),
        wikipedia_native_table=({k: wn[k] for k in ('name', 'rank', 'l1')} if wn else None),
        tier=tier, thin_on_wiktionary=thin,
        in_corpus=in_corpus, corpus_tag=tag if in_corpus else None, corpus_rows=rows, staged_rows=staged_rows,
        staging_ahead=bool(in_corpus and staged_rows and rows and staged_rows > rows * 1.01),
        corpus_variant_tags=variants, corpus_rows_all_tags=rows_all, corpus_related_tags=related or None,
        mapping_confidence=conf, mapping_note=why,
        bundle_id=bundles[0][0] if bundles else None, bundle_ids=[b[0] for b in bundles],
        bundle_bcp47=[b[1] for b in bundles], bundle_table=[b[2] for b in bundles],
        published_from=pub_from, published_tarball=published,
        staging_folder=folder_main, staging_folders=folders, bundle_staging_folders=sorted(bf),
        voice_audited=bool(voices), voice_names=sorted(voices), voice_audit_files=voice_files,
        source_notes=notes, source_parts=src_parts,
        kaikki_entries=k_entries, kaikki_dictionaries=kdicts, kaikki_lang_name=(kdicts[0]['name'] if kdicts else None),
        kaikki_note=k_note, kaikki_parent_dictionary=parent,
        vocab_scoping=({k: vs.get(k) for k in ('tok_cov', 'typ_cov', 'est_eff_cov', 'dict_entries', 'g2p_exact', 'cv_validated_hours', 'cv_sentences')} if vs else None),
        status=status, origins=r['origins'], note=' | '.join(note_parts) if note_parts else None,
    ))

covered = {}
for r in out:
    if r['in_corpus']:
        covered[r['corpus_tag']] = r['corpus_rows']
        covered.update(r['corpus_variant_tags'])
assert covered == per_lang, ('corpus tag mismatch', set(per_lang) ^ set(covered))
aliased = [(r['iso3'], r['corpus_tag'], r['corpus_rows']) for r in out if r['in_corpus'] and r['iso3'] != r['corpus_tag']]

# ----------------------------------------------------------------------------
# 5. Summary
# ----------------------------------------------------------------------------
def status_order(r):
    return {'absent': 0, 'published only': 1, 'in corpus': 2}[r['status']]


by_status, by_tier = {}, {}
for r in out:
    by_status[r['status']] = by_status.get(r['status'], 0) + 1
    by_tier[r['tier']] = by_tier.get(r['tier'], 0) + 1
by_tier_status = {}
for r in out:
    by_tier_status.setdefault(r['tier'], {}).setdefault(r['status'], 0)
    by_tier_status[r['tier']][r['status']] += 1


def fmt(r):
    l1 = r['l1_speakers_m']
    return (f"{r['name']} [{r['iso3'] or r['wiktionary_code']}{'/' + r['iso1'] if r['iso1'] else ''}]"
            f" L1={'n/a' if l1 is None else int(l1)}M kaikki={r['kaikki_entries'] if r['kaikki_entries'] is not None else 'not listed'}")


# (a) native-speakers list
native_recs = [next(r for r in out if r['iso3'] == w['iso3'] and (r['wikipedia_native_table'] or r['wikipedia_total_table'])) for w in wiki_native]
native_in = [r for r in native_recs if r['in_corpus']]
native_out = [r for r in native_recs if not r['in_corpus']]
# (b) kaikki >= 500
kaikki_dicts = [(n, i) for n, i in kaikki_iso.items() if i['senses'] >= HARVEST_MIN_SENSES]
rec_by_iso = {}
for r in out:
    if r['iso3']:
        rec_by_iso.setdefault(r['iso3'], r)
kaikki_in, kaikki_not = [], []
for n, i in kaikki_dicts:
    code = i['iso3'][0]['code'] if i['iso3'][0]['kind'] != 'wiktionary-only code' else None
    r = rec_by_iso.get(code) if code else next((x for x in out if x['wiktionary_code'] == i['iso3'][0]['code']), None)
    (kaikki_in if r is not None and r['in_corpus'] else kaikki_not).append((n, code, i['senses'], r))
kaikki_not.sort(key=lambda x: -x[2])
kaikki_in_exact = sum(1 for n, c, s, r in kaikki_in if r['iso3'] == r['corpus_tag'])
kaikki_not_living = [x for x in kaikki_not if x[3] and x[3]['language_type'] == 'living']
kaikki_not_types = {}
for n, c, s_, r in kaikki_not:
    t = r['language_type'] if r else '?'
    kaikki_not_types[t] = kaikki_not_types.get(t, 0) + 1
# (c) thin
def fmt_thin(r):
    return fmt(r) + (f" - IN CORPUS (`{r['corpus_tag']}`, {r['corpus_rows']:,} rows, {r['source_notes']})" if r['in_corpus'] else ' - absent')


thin = sorted([r for r in out if r['thin_on_wiktionary']], key=lambda r: -(r['l1_speakers_m'] or 0))
thin_not_in_kaikki = sum(1 for r in thin if r['kaikki_entries'] is None)
# (d) long tail
longtail = sorted([r for r in out if r['in_corpus'] and not r['on_wikipedia_lists'] and (r['kaikki_entries'] or 0) < THIN_SENSES],
                  key=lambda r: (r['kaikki_entries'] or 0))
absent = [r for r in out if r['status'] == 'absent' and r['on_wikipedia_lists']]
absent_10m = [fmt(r) for r in sorted(absent, key=lambda r: -(r['l1_speakers_m'] or -1)) if (r['l1_speakers_m'] or 0) >= 10 or (r['l1_speakers_m'] is None and (r['total_speakers_m'] or 0) >= 10)]
absent_1_10m = [fmt(r) for r in sorted(absent, key=lambda r: -(r['l1_speakers_m'] or 0)) if r['l1_speakers_m'] is not None and 1 <= r['l1_speakers_m'] < 10]
formerly = [dict(iso3=r['iso3'], name=r['name'], corpus_tag=r['corpus_tag'], corpus_rows=r['corpus_rows'], bundle_id=r['bundle_id'])
            for r in out if r['iso3'] in ('rus', 'ces', 'cat', 'swa')]
guesses = [(r['iso3'], r['corpus_tag'], r['name']) for r in out if r['in_corpus'] and r['mapping_confidence'] == 'guess']

summary = dict(
    generated=TODAY, repo_head_commit=f'{HEAD_COMMIT} (langs.json: resolve every corpus tag; wuu is Wu Chinese, not Wutunhua)',
    corpus=dict(entries=meta['entries'], language_tags=meta['languages'], splits=meta['splits'], skipped_rows=meta['skipped_rows']),
    records=len(out), set_a_corpus_base_languages=len(base_tags),
    counts_by_status=by_status, counts_by_tier=by_tier, counts_by_tier_and_status=by_tier_status,
    tier_definition=dict(speakers='on either Wikipedia list', archive='in corpus and on neither list (takes precedence over harvestable: nothing left to harvest)',
                         staged='harvested (a staged lexicon, with or without a bundle in build.py) but not yet in the training corpus: it gets there with the next corpus rebuild and retrain',
                         harvestable='not in corpus, on neither list, not staged, >= %d kaikki senses' % HARVEST_MIN_SENSES),
    thin_on_wiktionary_definition=f'L1 >= {THIN_L1_M}M and own kaikki dictionary < {THIN_SENSES} senses (not listed counts as 0); parent/macrolanguage dictionaries are not counted',
    in_corpus_records_note=f'{len(base_tags)} corpus base languages + {len(aliased)} codes aliased onto corpus tags ({", ".join(f"{a}-> {b}" for a, b, _ in aliased)}); those records repeat the rows of the aliased tags',
    a_native_speakers=dict(source='Wikipedia "List of languages by number of native speakers"', revision_id=REVID_NATIVE, fetched=TODAY,
                           rows=len(wiki_native), in_corpus=len(native_in), not_in_corpus=len(native_out),
                           not_in_corpus_list=[fmt(r) for r in sorted(native_out, key=lambda r: -(r['l1_speakers_m'] or 0))],
                           note='the main table has 29 rows (not 100+): it only lists languages with >= ~50M native speakers; 27 of them are also on the total-speakers list, the new ones are Punjabi (no ISO link in the row) and it supplies Javanese L1'),
    b_kaikki=dict(dictionaries_ge_500=len(kaikki_dicts), in_corpus=len(kaikki_in), in_corpus_exact_tag=kaikki_in_exact,
                  in_corpus_by_alias=len(kaikki_in) - kaikki_in_exact, not_in_corpus=len(kaikki_not),
                  not_in_corpus_by_type=kaikki_not_types, not_in_corpus_living=len(kaikki_not_living),
                  largest_60_not_in_corpus=[dict(rank=i + 1, name=n, iso3=c, senses=s, language_type=(r['language_type'] if r else None)) for i, (n, c, s, r) in enumerate(kaikki_not[:60])],
                  largest_40_living_not_in_corpus=[dict(rank=i + 1, name=n, iso3=c, senses=s) for i, (n, c, s, r) in enumerate(kaikki_not_living[:40])]),
    c_thin_on_wiktionary=[fmt_thin(r) for r in thin], c_thin_count=len(thin), c_thin_in_corpus=sum(1 for r in thin if r['in_corpus']),
    d_corpus_long_tail=[fmt(r) for r in longtail],
    absent_on_wikipedia_lists_ge10m_l1=absent_10m, absent_on_wikipedia_lists_1_to_10m_l1=absent_1_10m,
    formerly_published_only_now_in_corpus=formerly,
    published_only=[r['name'] for r in out if r['status'] == 'published only'],
    mapping_guesses=[dict(iso3=a, corpus_tag=b, name=c) for a, b, c in guesses],
    variant_tags_folded_into_base={r['iso3']: r['corpus_variant_tags'] for r in out if r['corpus_variant_tags']},
    caveats=[
        'kaikki per-language pages (kaikki.org/dictionary/<Name>/index.html) carry NO ISO 639-3 code (verified on Macedonian and Chinese: only a JSON-LD breadcrumb). Codes were resolved instead from Wiktionary\'s own language table (Module:list of languages, csv format, via action=expandtemplates), which is where kaikki\'s names come from; 2-letter Wiktionary codes were mapped to ISO 639-3 through the SIL Part-1 column.',
        f'{sum(1 for r in out if r["code_status"] == "wiktionary-only")} kaikki dictionaries use Wiktionary-only codes (proto-languages, dialect clusters such as Hokkien nan-hbl); they have no ISO 639-3 equivalent, are recorded with iso3 null and cannot be matched to the corpus by code.',
        'The native-speakers list has 29 rows, so the "speakers" tier is the union of both lists (39 languages), not a full >=1M L1 list.',
        'kaikki counts are senses, not headwords; the index only lists languages with >= ~500 senses.',
        'Individual languages under a macrolanguage are mapped only where the corpus data really is that variety (swh->swa, pes->fas, arb->ara, zsm->msa); e.g. Central Kurdish (ckb) is NOT counted as covered by the Kurmanji-only kur bundle.',
        'Corpus variant tags (eng-UK, eng-US, spa-ES, spa-LatAm, por-BR, por-PT, cym-North, cym-South, hye-East, hye-West, ben-Dhaka, ben-Rarh) are folded into their base-language record.',
    ],
)
ledger = dict(
    _about='Coverage ledger for voicegarden-lexicons. Set A = corpus base languages; set B = two Wikipedia speaker lists (total speakers, native speakers); set C = every kaikki.org dictionary with >= 500 senses. Generated 2026-11-29. tier: speakers | harvestable | archive. status: in corpus | published only | absent.',
    sources=dict(
        wikipedia_total=dict(url='https://en.wikipedia.org/wiki/List_of_languages_by_total_number_of_speakers', api='action=parse&prop=text', revision_id=REVID_TOTAL, fetched=TODAY, rows=38),
        wikipedia_native=dict(url='https://en.wikipedia.org/wiki/List_of_languages_by_number_of_native_speakers', api='action=parse&prop=text', revision_id=REVID_NATIVE, fetched=TODAY, rows=29),
        kaikki=dict(url='https://kaikki.org/dictionary/index.html', fetched=TODAY, last_modified='Sat, 31 Oct 2026 05:15:18 GMT', dump='enwiktionary 2026-10-01, wiktextract 2026-10-30',
                    metric='senses per language as shown on the index page (proxy for entries)', dictionaries_listed=kaikki_n, min_senses_listed=kaikki_min,
                    per_language_pages='carry no ISO code; not fetched'),
        kaikki_iso_resolution=dict(file='_kaikki_iso.json', method='kaikki name -> Wiktionary "Module:list of languages, csv format" (en.wiktionary.org API expandtemplates) -> ISO 639-3; Part-1 codes mapped via SIL', resolved=sum(1 for v in kaikki_iso.values() if v['iso3']), unresolved=[n for n, v in kaikki_iso.items() if not v['iso3']]),
        iso6393='https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab and iso-639-3-macrolanguages.tab (fetched 2026-11-29)'),
    summary=summary, languages=out)
json.dump(ledger, open(OUT / 'coverage-ledger.json', 'w'), indent=1, ensure_ascii=False)

# ----------------------------------------------------------------------------
# 6. Markdown
# ----------------------------------------------------------------------------
L = ['# Coverage ledger — voicegarden-lexicons\n',
     f"Generated {TODAY} from repo HEAD `{HEAD_COMMIT}` (clean tree). Corpus: {meta['entries']:,} entries, {meta['languages']} tags. Tiers: **speakers** (on either Wikipedia list), **harvestable** (not in corpus, on neither list, ≥ {HARVEST_MIN_SENSES} kaikki senses), **archive** (in corpus, on neither list). `kaikki` = senses in the dictionary index (enwiktionary 2026-10-01); \"not listed\" = no dictionary in the index (≥ {kaikki_min} senses required).\n",
     '## Summary\n',
     f"Records: {len(out)} = {len(base_tags)} corpus base languages + 2 Wikipedia lists (38 + 29 rows, 39 distinct languages) + {sum(1 for r in out if r['tier'] == 'harvestable')} harvestable kaikki dictionaries not otherwise covered. Status: " + ', '.join(f'{k}: {v}' for k, v in sorted(by_status.items())) + '. Tier: ' + ', '.join(f'{k}: {v}' for k, v in sorted(by_tier.items())) + '.\n',
     f"### (a) Native-speakers list (Wikipedia, revision {REVID_NATIVE}, {len(wiki_native)} rows)\n",
     f"**{len(wiki_native)} languages on the list; {len(native_in)} are in the corpus; {len(native_out)} are not:** (the Punjabi row has no ISO link; it was assigned `pan`, which matches corpus tag `pan` — a guess, see notes)\n"]
L += [f"- {fmt(r)}" for r in sorted(native_out, key=lambda r: -(r['l1_speakers_m'] or 0))]
L.append(f"\n### (b) kaikki dictionaries with ≥ {HARVEST_MIN_SENSES} senses\n")
L.append(f"**{len(kaikki_dicts)} dictionaries qualify; {len(kaikki_in)} are in the corpus ({kaikki_in_exact} by exact ISO-3 tag, {len(kaikki_in) - kaikki_in_exact} by alias/macrolanguage); {len(kaikki_not)} are not.** The 60 largest that are not:\n")
L.append(f"Of the {len(kaikki_not)}, {len(kaikki_not_living)} are living languages; by type: " + ', '.join(f'{k}: {v}' for k, v in sorted(kaikki_not_types.items(), key=lambda x: -x[1])) + '.\n')
L.append('| # | kaikki dictionary | iso3 / Wiktionary code | senses | type | note |')
L.append('|---|---|---|---|---|---|')
for i, (n, c, s, r) in enumerate(kaikki_not[:60]):
    note = (r['mapping_note'] or r['note'] or '')[:110] if r else ''
    L.append(f"| {i + 1} | {n} | {c or (r['wiktionary_code'] if r else '?')} | {s:,} | {r['language_type'] if r else '?'} | {note.replace('|', '/')} |")
L.append('\nLargest 40 **living** languages not in the corpus:\n')
L.append(', '.join(f"{x['name']} ({x['iso3']}, {x['senses']:,})" for x in summary['b_kaikki']['largest_40_living_not_in_corpus']))
L.append(f"\n### (c) thin_on_wiktionary: ≥ {THIN_L1_M}M L1 speakers but < {THIN_SENSES:,} kaikki senses ({len(thin)} languages — kaikki cannot fix these)\n")
L += [f"- {fmt_thin(r)}" for r in thin] or ['- (none)']
L.append(f"\n{sum(1 for r in thin if r['in_corpus'])} of these are in the corpus (thin dictionaries, need a non-Wiktionary source); {len(thin) - sum(1 for r in thin if r['in_corpus'])} are absent entirely; {thin_not_in_kaikki} have no kaikki dictionary at all.\n")
L.append(f"\n### (d) Corpus languages on neither Wikipedia list with < {THIN_SENSES:,} kaikki senses ({len(longtail)} — the long tail we carry)\n")
L += [f"- {fmt(r)} — corpus `{r['corpus_tag']}` {r['corpus_rows']:,} rows, {r['source_notes']}" for r in longtail] or ['- (none)']
L.append('\n### Absent (on a Wikipedia list) by L1\n')
L.append('≥ 10M L1:\n')
L += [f"- {x}" for x in absent_10m] or ['- (none)']
L.append('\n1–10M L1:\n')
L += [f"- {x}" for x in absent_1_10m] or ['- (none)']
L.append('\n**Published only:** ' + (', '.join(summary['published_only']) or 'none') + '\n')
L.append('**Formerly "published only", now in corpus (commit 2249a96):** ' + '; '.join(f"{f['name']} (`{f['corpus_tag']}`, {f['corpus_rows']:,} rows, bundle `{f['bundle_id']}`)" for f in formerly) + '\n')
L.append('**Mapping guesses (corpus tag assigned through a macrolanguage):** ' + ('; '.join(f"{c} `{a}` -> `{b}`" for a, b, c in guesses) or 'none') + '\n')
L.append('**Corpus variant tags folded into base records:** ' + ', '.join(f'{b}: {", ".join(v)}' for b, v in summary['variant_tags_folded_into_base'].items()) + '\n')
L.append('### Caveats\n')
L += [f'- {c}' for c in summary['caveats']]
L.append('\n## Data sources\n')
L.append(f"- Wikipedia total-speakers list: revision {REVID_TOTAL}, fetched {TODAY} — worked (1 request, 38 rows).")
L.append(f"- Wikipedia native-speakers list: revision {REVID_NATIVE}, fetched {TODAY} — worked (1 request, 29 rows).")
L.append("- kaikki dictionary index: worked (471 dictionaries). kaikki per-language pages: carry **no** ISO code, so they were not fetched. ISO codes instead resolved from Wiktionary's language table via the en.wiktionary API (1 request) — worked; 471/471 names resolved (45 only to Wiktionary-only codes).")
L.append('- SIL ISO 639-3 + macrolanguage tables — worked.')
L.append('- Repo: corpus/meta.json, build.py (ast), scripts/audit_voice_tokens.py (ast), langs.json (157 entries, re-read), audit/vocabulary-scoping.json, staging/ listings — read only; build.py was not executed.\n')
L.append('## Ledger\n')
L.append('★ = on a Wikipedia speaker list. Sorted: speakers tier (in corpus last), then harvestable by kaikki senses, then archive by kaikki senses.\n')
L.append('| Language | ISO | Tier | L1 (M) | Status | Corpus tag (rows) | Bundle | Voice audit | Sources | kaikki | Mapping / notes |')
L.append('|---|---|---|---|---|---|---|---|---|---|---|')
tier_order = {'speakers': 0, 'staged': 1, 'harvestable': 2, 'archive': 3}
for r in sorted(out, key=lambda r: (tier_order[r['tier']], r['in_corpus'], -(r['kaikki_entries'] or 0), r['name'] or '')):
    tagc = f"`{r['corpus_tag']}` ({r['corpus_rows']:,})" if r['in_corpus'] else '—'
    if r['corpus_variant_tags']:
        tagc += ' + ' + ', '.join(f"`{k}` ({v:,})" for k, v in r['corpus_variant_tags'].items())
    bund = ', '.join(f"`{b}`" + (' (LANGUAGES)' if x == 'LANGUAGES' else '') for b, x in zip(r['bundle_ids'], r['bundle_table'])) or '—'
    aud = (f"yes ({', '.join(r['voice_names'])})" if r['voice_audited'] else 'no')
    k = f"{r['kaikki_entries']:,}" if r['kaikki_entries'] is not None else ('not listed' if r['tier'] != 'harvestable' else '—')
    mp = r['mapping_confidence']
    extra = ' — '.join(x for x in [r['mapping_note'], r['note'], r['kaikki_note'] if r['kaikki_entries'] is None else None] if x)
    if extra:
        mp += ' — ' + extra.replace('|', '/').replace('\n', ' ')[:260]
    nm = (r['name'] or '').replace('|', '/')
    code = r['iso3'] or f"~{r['wiktionary_code']}~"
    L.append(f"| {nm}{' ★' if r['on_wikipedia_lists'] else ''}{' ⚠thin' if r['thin_on_wiktionary'] else ''} | {code}{'/' + r['iso1'] if r['iso1'] else ''} | {r['tier']} | {int(r['l1_speakers_m']) if r['l1_speakers_m'] is not None else '—'} | {r['status']} | {tagc} | {bund} | {aud} | {r['source_notes']} | {k} | {mp} |")
(OUT / 'coverage-ledger.md').write_text('\n'.join(L) + '\n', encoding='utf-8')

# ----------------------------------------------------------------------------
# 7. Validation
# ----------------------------------------------------------------------------
REQ = ['name', 'iso3', 'iso1', 'l1_speakers_m', 'total_speakers_m', 'in_corpus', 'corpus_tag', 'corpus_rows','staged_rows', 'staging_ahead', 'bundle_id',
       'staging_folder', 'voice_audited', 'voice_names', 'source_notes', 'kaikki_entries', 'status', 'mapping_confidence', 'tier', 'thin_on_wiktionary', 'language_type']
loaded = json.load(open(OUT / 'coverage-ledger.json'))
assert len(loaded['languages']) == len(out)
for r in loaded['languages']:
    missing = [k for k in REQ if k not in r]
    assert not missing, (r['iso3'], missing)
    assert r['status'] in ('in corpus', 'published only', 'staged, not published', 'absent') and r['tier'] in ('speakers', 'harvestable', 'archive', 'staged')
    assert r['mapping_confidence'] in ('high', 'guess') and isinstance(r['thin_on_wiktionary'], bool)
    assert (r['status'] == 'in corpus') == r['in_corpus']
    assert (r['tier'] == 'archive') == (r['in_corpus'] and not r['on_wikipedia_lists'])
    assert (r['tier'] == 'harvestable') == (not r['in_corpus'] and not r['on_wikipedia_lists'] and r['status'] == 'absent')
    assert (r['tier'] == 'staged') == (not r['in_corpus'] and not r['on_wikipedia_lists'] and r['status'] != 'absent')
print('JSON loads; required keys present on all', len(loaded['languages']), 'records; corpus rows reconcile with meta.json')
print('status', by_status, '| tier', by_tier)
print('\n(a) native list:', len(wiki_native), 'rows; in corpus', len(native_in), '; not in corpus', len(native_out))
for r in sorted(native_out, key=lambda r: -(r['l1_speakers_m'] or 0)): print('  -', fmt(r))
print('\n(b) kaikki >=500:', len(kaikki_dicts), '| in corpus', len(kaikki_in), f'(exact {kaikki_in_exact}, alias {len(kaikki_in) - kaikki_in_exact}) | not', len(kaikki_not))
for i, (n, c, s, r) in enumerate(kaikki_not[:60]): print(f'  {i + 1:2d}. {n:34s} {c or "~" + r["wiktionary_code"] + "~":14s} {s:>8,}')
print('\n(c) thin:', [fmt(r) for r in thin])
print('\n(d) long tail:', len(longtail))
for r in longtail: print(f"  - {r['name']} [{r['iso3']}] kaikki={r['kaikki_entries']} corpus={r['corpus_tag']} {r['corpus_rows']:,}")
print('\nabsent on wiki lists >=10M:', absent_10m)
print('absent on wiki lists 1-10M:', absent_1_10m)
print('guesses:', guesses)
print('aliased:', [(a, b) for a, b, _ in aliased])
print('sizes:', [(p.name, p.stat().st_size) for p in OUT.glob('coverage-ledger.*')])
