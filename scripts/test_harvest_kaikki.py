#!/usr/bin/env python3
"""The --fit filter of scripts/harvest_kaikki.py, on fixed cases.

  python3 scripts/test_harvest_kaikki.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harvest_kaikki as h  # noqa: E402

# a dictionary of the language, as --fit reads it: three words
LEXICON = "કામ\tk ɑ m\nનવું\tn ə ʋ ũ\nચીન\tt͡ʃ i n\n"

DUMP = [
    {"word": "કામ", "sounds": [{"ipa": "/kɑm/"}]},
    {"word": "નવું", "sounds": [{"ipa": "/nəʋũ/"}]},
    {"word": "-ચી", "sounds": [{"ipa": "/t͡ʃi/"}]},                 # an affix: fits
    {"word": "આ કામ", "sounds": [{"ipa": "/ɑ‿kɑm/"}]},              # a phrase: no
    {"word": "કોવિડ-૧૯", "sounds": [{"ipa": "/koʋid/"}]},          # a figure: no
    {"word": "ઈ.સ.", "sounds": [{"ipa": "/is/"}]},                  # punctuation: no
    {"word": "قلب", "sounds": [{"ipa": "/qəlb/"}]},                  # another script: no
    {"word": "કામ", "sounds": [{"ipa": "/kɑmʔ/"}]},                 # a repeat: the first wins
    {"word": "વગર", "sounds": []},                                  # no IPA
]


def rows_of(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        w, _, r = line.partition("\t")
        out[w] = r
    return out


class Fits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.lexicon = Path(cls.tmp.name) / "lexicon.tsv"
        cls.lexicon.write_text(LEXICON, encoding="utf-8")
        cls.fit = h.load_fit(cls.lexicon)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_lexicon_gives_its_letters_and_phones(self):
        letters, phones = self.fit
        # the consonants: the vowel signs and the anusvara are combining
        # marks, and fits() lets any mark through
        self.assertEqual(letters, set("કમનવચ"))
        self.assertEqual(phones, {"k", "ɑ", "m", "n", "ə", "ʋ", "ũ", "t͡ʃ", "i"})

    def test_a_word_the_lexicon_can_say(self):
        # "નવું" and "-ચી" carry vowel signs and an anusvara the lexicon's
        # letter set does not hold, and stand only on its consonants
        for word, row in (("કામ", "k ɑ m"), ("નવું", "n ə ʋ ũ"), ("-ચી", "t͡ʃ i"), ("ચીન", "t͡ʃ i n")):
            self.assertTrue(h.fits(word, row, self.fit), word)

    def test_a_word_it_cannot(self):
        for word, row in (("આ કામ", "ɑ ‿ k ɑ m"),          # two tokens
                          ("કોવિડ-૧૯", "k o ʋ i d"),       # a figure
                          ("ઈ.સ.", "i s"),                 # punctuation
                          ("قلب", "q ə l b"),               # letters the lexicon does not use
                          ("કામ", "k ɑ m ‿"),               # a phone it does not use
                          ("કામ", "k ɑ m q")):
            self.assertFalse(h.fits(word, row, self.fit), word)


class Harvest(unittest.TestCase):
    def run_harvest(self, fit) -> tuple[int, int, dict[str, str]]:
        with tempfile.TemporaryDirectory() as tmp:
            tsv = Path(tmp) / "kaikki.tsv"
            wrote, left = h.harvest_stream((json.dumps(e) for e in DUMP), tsv, 0, fit)
            return wrote, left, rows_of(tsv)

    def test_without_fit_every_row_with_ipa_is_kept(self):
        wrote, left, rows = self.run_harvest(None)
        self.assertEqual((wrote, left), (7, 0))
        self.assertEqual(rows["કામ"], "k ɑ m")                     # first IPA wins on a repeat
        self.assertIn("આ કામ", rows)

    def test_with_fit_only_what_the_lexicon_can_say(self):
        with tempfile.TemporaryDirectory() as tmp:
            lexicon = Path(tmp) / "lexicon.tsv"
            lexicon.write_text(LEXICON, encoding="utf-8")
            wrote, left, rows = self.run_harvest(h.load_fit(lexicon))
        self.assertEqual((wrote, left), (3, 4))
        self.assertEqual(rows, {"કામ": "k ɑ m", "નવું": "n ə ʋ ũ", "-ચી": "t͡ʃ i"})


if __name__ == "__main__":
    unittest.main()
