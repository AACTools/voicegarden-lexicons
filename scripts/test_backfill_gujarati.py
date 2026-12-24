#!/usr/bin/env python3
"""The readers' tables and the conventions of scripts/backfill_gujarati.py,
on fixed cases.

  python3 scripts/test_backfill_gujarati.py
"""
from __future__ import annotations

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


class CommittedFiles(unittest.TestCase):
    """staging/guj/merged.tsv and the backfill behind it"""

    @classmethod
    def setUpClass(cls):
        cls.lexicon = f.load_tsv(f.STAGING / "merged.tsv")
        cls.backfill = f.load_tsv(f.STAGING / "backfill.tsv")

    def test_the_rows_stand_on_the_attested_lexicon(self):
        self.assertEqual(f.check_conventions(self.lexicon), [])
        self.assertTrue(set(self.backfill) <= set(f.NUMBERS))
        self.assertFalse(set(self.backfill) & set(self.lexicon))
        self.assertEqual(len(self.backfill), 38)
        phones = {p for row in self.backfill.values() for p in row.split()}
        attested = {p for row in self.lexicon.values() for p in row.split()}
        self.assertFalse(phones - attested)                       # no symbol the lexicon does not have

    def test_the_settled_rows_are_in_the_file_as_written(self):
        for word, (row, _) in f.SETTLED.items():
            self.assertEqual(self.backfill.get(word), row)


if __name__ == "__main__":
    unittest.main()
