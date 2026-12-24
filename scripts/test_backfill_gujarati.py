#!/usr/bin/env python3
"""The readers' tables and the committed files of scripts/backfill_gujarati.py,
on fixed cases.

  python3 scripts/test_backfill_gujarati.py
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backfill_gujarati as f  # noqa: E402


def espeak(line: str) -> list[str] | None:
    """espeak-ng -x --sep=| output, as a row of the lexicon"""
    return f.espeak_row(f.parse_espeak_line(line))


class EspeakLine(unittest.TestCase):
    def test_a_line_becomes_a_row(self):
        self.assertEqual(espeak("p|'a:|s|e:"), ["p", "ɑ", "s", "eː"])                     # પાસે
        self.assertEqual(espeak("b|,e:|t|a:|l|'i:|s"), ["b", "eː", "t̪", "ɑ", "l", "i", "s"])   # બેતાલીસ
        self.assertEqual(espeak("c|'aU|d"), ["t͡ʃ", "ə", "u", "d̪"])                         # ચૌદ
        self.assertEqual(espeak("s|'a:|t"), ["s", "ɑ", "t̪"])

    def test_a_star_is_a_r_between_vowels(self):
        self.assertEqual(espeak("c|o:|*|'a:|n.|u~"), ["t͡ʃ", "o", "ɾ", "ɑ", "ɳ", "ũ"])     # ચોરાણું

    def test_a_virama_doubles_before_a_vowel_and_not_before_a_consonant(self):
        self.assertEqual(espeak("s|'I|t:|e:|r"), ["s", "i", "t̪", "t̪", "eː", "ɾ"])          # સિત્તેર
        self.assertEqual(espeak("s|I|t:|j|'o:|t|e:|r"), ["s", "i", "t̪", "j", "o", "t̪", "eː", "ɾ"])   # સિત્યોતેર
        self.assertEqual(espeak("'V|c#:|u~"), ["ə", "t͡ʃ", "t͡ʃʰ", "ũ"])                    # અચ્છું

    def test_anusvara_and_the_places(self):
        self.assertEqual(espeak("'V|N|k"), ["ə", "ŋ", "k"])                                    # અંક
        self.assertEqual(espeak("k#|'V|n^|J|@3|r"), ["kʰ", "ə", "ɲ", "d͡ʒ", "ə", "ɾ"])        # ખંજર
        self.assertEqual(espeak(",V|t.|t.#|a:|v|'i:|s"), ["ə", "ʈ", "ʈʰ", "ɑ", "ʋ", "i", "s"])   # અઠ્ઠાવીસ
        self.assertEqual(f.espeak_row(["V", "N"]), ["ə\u0303"])                                 # nothing to agree with: the vowel

    def test_spaces_vowel_signs_and_the_unknown(self):
        self.assertEqual(espeak("V k: V l"), ["ə", "k", "k", "ə", "l"])                       # અક્કલ, phonemes cut by spaces
        self.assertEqual(espeak("#X2'a:"), ["ɑ"])                                               # the sign ા on its own
        self.assertIsNone(espeak("p|x"))                                                        # a mnemonic outside the table
        self.assertIsNone(espeak(""))


class Voca(unittest.TestCase):
    def test_symbols(self):
        self.assertEqual(f.segment("tʃʰe", ["tʃʰ", "tʃ", "e"]), ["tʃʰ", "e"])                  # the longest symbol first
        self.assertEqual(f.voca_row(["p", "a", "s", "e"]), ["p", "ɑ", "s", "eː"])
        self.assertEqual(f.voca_row(["tʃʰ", "e"]), ["t͡ʃʰ", "eː"])
        self.assertEqual(f.voca_row(["b", "e", "t̪", "a", "l", "i", "s"]), ["b", "eː", "t̪", "ɑ", "l", "i", "s"])
        self.assertIsNone(f.voca_row(["q"]))


class Conventions(unittest.TestCase):
    def test_dha_is_a_flap_and_cho_is_open(self):
        self.assertEqual(f.fold(["s", "u", "ɖ", "t̪", "ɑ", "l", "i", "s"], "સુડતાલીસ"), ["s", "u", "ɽ", "t̪", "ɑ", "l", "i", "s"])
        self.assertEqual(f.fold(["t͡ʃ", "o", "ɾ", "j", "ɑ", "s", "i"], "ચોર્યાસી"), ["t͡ʃ", "ɔ", "ɾ", "j", "ɑ", "s", "i"])
        self.assertEqual(f.fold(["t͡ʃ", "o", "ɾ", "ɑ", "ɳ", "ũ"], "ચોરાણું"), ["t͡ʃ", "ɔ", "ɾ", "ɑ", "ɳ", "ũ"])

    def test_nothing_else_moves(self):
        for word, row in (("તોતેર", "t̪ o t̪ eː ɾ"), ("ઓગણસિત્તેર", "o ɡ ə ɳ s i t̪ t̪ eː ɾ"), ("અઠ્યાસી", "ə ʈʰ j ɑ s i")):
            self.assertEqual(f.fold(row.split(), word), row.split(), word)


class NumberList(unittest.TestCase):
    def test_it_is_cldr_s_spellout(self):
        self.assertEqual(len(f.NUMBERS), 100)
        self.assertEqual(len(set(f.NUMBERS)), 100)
        self.assertEqual(f.NUMBERS[0], "શૂન્ય")
        self.assertEqual(f.NUMBERS[42], "બેતાલીસ")
        self.assertEqual(f.NUMBERS[99], "નવાણું")
        self.assertEqual(f.SCALE, ["સો", "હજાર", "લાખ", "કરોડ"])

    def test_the_settled_words_are_numbers(self):
        self.assertTrue(set(f.SETTLED) <= set(f.NUMBERS))


class RunningText(unittest.TestCase):
    def test_a_token_wholly_in_gujarati(self):
        self.assertTrue(f.gujarati("ગામમાં"))
        self.assertFalse(f.gujarati("gujarat"))
        self.assertFalse(f.gujarati("ગામમાં1"))
        self.assertFalse(f.gujarati("tvગામ"))

    def test_markup_goes_and_what_a_reader_sees_stays(self):
        self.assertEqual(f.strip_wikitext("'''ગુજરાત''' એક [[ભારત|દેશ]] છે."), "ગુજરાત એક દેશ છે.")
        self.assertEqual(f.strip_wikitext("વસ્તી<ref>ગણતરી ૨૦૧૧</ref> છે.<ref name=ગણતરી/>"), "વસ્તી છે.")
        self.assertEqual(f.strip_wikitext("[[શ્રેણી:ગામો]] અને [https://x.org ભારત] છે."), "અને ભારત છે.")
        self.assertEqual(f.strip_wikitext("== ઇતિહાસ ==\nગુજરાતનો ઇતિહાસ જૂનો છે."), "ઇતિહાસ\nગુજરાતનો ઇતિહાસ જૂનો છે.")

    def test_a_templates_values_stay_and_its_name_goes(self):
        self.assertEqual(f.strip_wikitext("{{ગામ|નામ=બીલીયા|તાલુકો=સિદ્ધપુર}} એક ગામ છે."), "બીલીયા સિદ્ધપુર એક ગામ છે.")


class CommittedFiles(unittest.TestCase):
    """staging/guj/merged.tsv, the ranked candidates and the backfill behind it"""

    @classmethod
    def setUpClass(cls):
        cls.lexicon = f.load_tsv(f.STAGING / "merged.tsv")
        cls.backfill = f.load_tsv(f.STAGING / "backfill.tsv")
        cls.info = json.loads((f.STAGING / "lookup-candidates.json").read_text(encoding="utf-8"))
        cls.candidates = [w for w, _ in cls.info["candidates"]]
        cls.numbers = {w: row for w, row in cls.backfill.items() if w in f.NUMBERS or w in f.SCALE}
        cls.running = {w: row for w, row in cls.backfill.items() if w not in cls.numbers}
        cls.attested_phones = {p for row in cls.lexicon.values() for p in row.split()}

    def test_the_number_rows_stand_on_the_attested_lexicon(self):
        self.assertEqual(f.check_conventions(self.lexicon), [])
        self.assertEqual(len(self.numbers), 38)
        self.assertFalse(set(self.numbers) & set(self.lexicon))
        for word, (row, _) in f.SETTLED.items():
            self.assertEqual(self.numbers.get(word), row)

    def test_the_running_text_rows_are_among_the_candidates(self):
        self.assertTrue(self.running)
        self.assertTrue(set(self.running) <= set(self.candidates))
        self.assertFalse((set(self.running) | set(self.candidates)) & set(self.lexicon))
        for w in self.candidates:
            self.assertTrue(f.gujarati(w), w)

    def test_no_row_has_a_symbol_the_lexicon_does_not_have(self):
        for w, row in self.backfill.items():
            self.assertFalse(set(row.split()) - self.attested_phones, w)

    def test_the_candidates_are_the_most_frequent_misses(self):
        counts = [n for _, n in self.info["candidates"]]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertGreaterEqual(min(counts), self.info["min_count"])
        self.assertLessEqual(len(counts), self.info["max_candidates"])
        self.assertGreater(self.info["tokens"], 100_000)

    def test_the_numbers_come_first_then_the_candidates_in_order(self):
        order = {w: n for n, w in enumerate(f.NUMBERS + f.SCALE)}
        rank = {w: i for i, w in enumerate(self.candidates)}
        want = sorted(self.numbers, key=order.get) + sorted(self.running, key=rank.get)
        self.assertEqual(list(self.backfill), want)


if __name__ == "__main__":
    unittest.main()
