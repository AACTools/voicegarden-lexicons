#!/usr/bin/env python3
"""Pull (word, romanisation, IPA) triples out of kaikki.org's "Chinese" dump.

The dump is the English Wiktionary's extraction with lang_code zh. Each
entry's `sounds` list is the expanded zh-pron template: for every reading
(a=, b=, ...) it lists the romanisations of that reading followed by its
Sinological IPA, tagged "Standard-Chinese" (Mandarin) or "Guangzhou"
(Cantonese). A legacy summary block (tags Mandarin, Standard, Pinyin)
carries no IPA and is skipped.

Pairing rule: an IPA tagged Mandarin + Standard-Chinese is paired with the
most recent Pinyin tagged Mandarin + Standard-Chinese + Pinyin (not
"phonetic"); an IPA tagged Cantonese + Guangzhou with the most recent
Jyutping tagged Cantonese + Guangzhou + Jyutping. Only words written
entirely in Han characters are kept, as in the lexicons.

Outputs, in runs-chinese/raw/:
  kaikki_cmn.tsv     word, pinyin, IPA        one line per pair (learn_tables.py reads this)
  kaikki_yue.tsv     word, jyutping, IPA
  kaikki_words.tsv   word, every pinyin, every jyutping

    python3 scripts/chinese_readings/extract_kaikki.py [DUMP.jsonl]
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
RAW = REPO / "runs-chinese" / "raw"


def is_han(ch: str) -> bool:
    o = ord(ch)
    return (
        0x3400 <= o <= 0x4DBF        # Extension A
        or 0x4E00 <= o <= 0x9FFF     # unified ideographs
        or 0xF900 <= o <= 0xFAFF     # compatibility ideographs
        or 0x20000 <= o <= 0x323AF   # Extensions B to H and I, compatibility supplement
        or 0x2E80 <= o <= 0x2FDF     # radicals
        or 0x3005 <= o <= 0x3007     # 々 〇
    )


def han_word(w: str) -> bool:
    return bool(w) and all(is_han(c) for c in w)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", nargs="?", type=Path, default=RAW / "kaikki.org-dictionary-Chinese.jsonl")
    ap.add_argument("--raw", type=Path, default=RAW)
    args = ap.parse_args()
    stats: Counter[str] = Counter()
    n_cm = n_yu = 0
    seen_word: dict[str, list[list[str]]] = {}
    args.raw.mkdir(parents=True, exist_ok=True)
    with (args.raw / "kaikki_cmn.tsv").open("w", encoding="utf-8") as fcm, \
            (args.raw / "kaikki_yue.tsv").open("w", encoding="utf-8") as fyu:
        with args.dump.open(encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    stats["bad_json"] += 1
                    continue
                if e.get("lang_code") != "zh":
                    stats["not_zh"] += 1
                    continue
                word = unicodedata.normalize("NFC", (e.get("word") or "").strip())
                if not han_word(word):
                    stats["not_han"] += 1
                    continue
                stats["han_entries"] += 1
                last_pin = last_jut = None
                pins: list[str] = []
                juts: list[str] = []
                for s in e.get("sounds") or []:
                    tags = set(s.get("tags") or [])
                    if s.get("zh_pron"):
                        if {"Mandarin", "Standard-Chinese", "Pinyin"} <= tags and "phonetic" not in tags:
                            last_pin = s["zh_pron"]
                        elif {"Cantonese", "Guangzhou", "Jyutping"} <= tags:
                            last_jut = s["zh_pron"]
                        continue
                    if not s.get("ipa"):
                        continue
                    if {"Mandarin", "Standard-Chinese", "Sinological-IPA"} <= tags:
                        if last_pin is not None:
                            fcm.write(f"{word}\t{last_pin}\t{s['ipa']}\n")
                            pins.append(last_pin)
                            n_cm += 1
                    elif {"Cantonese", "Guangzhou", "Sinological-IPA"} <= tags:
                        if last_jut is not None:
                            fyu.write(f"{word}\t{last_jut}\t{s['ipa']}\n")
                            juts.append(last_jut)
                            n_yu += 1
                if pins or juts:
                    prev = seen_word.setdefault(word, [[], []])
                    prev[0].extend(p for p in pins if p not in prev[0])
                    prev[1].extend(j for j in juts if j not in prev[1])
    with (args.raw / "kaikki_words.tsv").open("w", encoding="utf-8") as fw:
        for w, (p, j) in sorted(seen_word.items()):
            fw.write(f"{w}\t{';'.join(p)}\t{';'.join(j)}\n")
    stats["cmn_pairs"] = n_cm
    stats["yue_pairs"] = n_yu
    stats["words_with_a_reading"] = len(seen_word)
    for k, v in sorted(stats.items()):
        print(f"{k}\t{v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
