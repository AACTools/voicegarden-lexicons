#!/usr/bin/env python3
"""The accent conversion of scripts/backfill_english.py, on fixed cases.

  python3 scripts/test_backfill_english.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backfill_english as f  # noqa: E402


def us_to_uk(word: str, row: str) -> str:
    return " ".join(f.convert(row.split(), word, "uk"))


def uk_to_us(word: str, row: str) -> str:
    return " ".join(f.convert(row.split(), word, "us"))


class AmericanToBritish(unittest.TestCase):
    def test_the_regular_correspondences(self):
        self.assertEqual(us_to_uk("car", "k ˈ ɑ ɹ"), "k ˈ ɑː")                 # the r goes, the vowel pays
        self.assertEqual(us_to_uk("colour", "k ˈ ʌ l ɚ"), "k ˈ ʌ l ə")
        self.assertEqual(us_to_uk("harder", "h ˈ ɑ ɹ d ɚ"), "h ˈ ɑː d ə")
        self.assertEqual(us_to_uk("bird", "b ˈ ɚ d"), "b ˈ ɜː d")                # a stressed NURSE vowel
        self.assertEqual(us_to_uk("going", "ɡ ˈ o ʊ ɪ ŋ"), "ɡ ˈ ə ʊ ɪ ŋ")       # GOAT
        self.assertEqual(us_to_uk("schedule", "s k ˈ ɛ d͡ʒ u l"), "s k ˈ ɛ d͡ʒ uː l")
        self.assertEqual(us_to_uk("idea", "a ɪ d ˈ i ə"), "a ɪ d ˈ iː ə")
        self.assertEqual(us_to_uk("cost", "k ˈ ɔ s t"), "k ˈ ɒ s t")            # CLOTH
        self.assertEqual(us_to_uk("caught", "k ˈ ɔ t"), "k ˈ ɔː t")            # THOUGHT

    def test_what_the_spelling_decides(self):
        self.assertEqual(us_to_uk("hot", "h ˈ ɑ t"), "h ˈ ɒ t")                # LOT: an o
        self.assertEqual(us_to_uk("drama", "d ɹ ˈ ɑ m ə"), "d ɹ ˈ ɑː m ə")      # PALM: an a
        self.assertEqual(us_to_uk("bath", "b ˈ æ θ"), "b ˈ ɑː θ")               # BATH
        self.assertEqual(us_to_uk("dance", "d ˈ æ n s"), "d ˈ ɑː n s")
        self.assertEqual(us_to_uk("advanced", "ə d v ˈ æ n s t"), "ə d v ˈ ɑː n s t")   # a silent e before the ending
        self.assertEqual(us_to_uk("gas", "ɡ ˈ æ s"), "ɡ ˈ æ s")                 # spelled like BATH, said with æ
        self.assertEqual(us_to_uk("hand", "h ˈ æ n d"), "h ˈ æ n d")

    def test_what_does_not_change(self):
        for word, row in (("account", "ə k ˈ a ʊ n t"), ("levels", "l ˈ ɛ v ə l z"), ("about", "ə b ˈ a ʊ t"), ("cat", "k ˈ æ t")):
            self.assertEqual(us_to_uk(word, row), row, word)


class BritishToAmerican(unittest.TestCase):
    def test_the_regular_correspondences(self):
        self.assertEqual(uk_to_us("colour", "k ˈ ʌ l ə"), "k ˈ ʌ l ɚ")
        self.assertEqual(uk_to_us("car", "k ˈ ɑː"), "k ˈ ɑ ɹ")
        self.assertEqual(uk_to_us("bath", "b ˈ ɑː θ"), "b ˈ æ θ")
        self.assertEqual(uk_to_us("hot", "h ˈ ɒ t"), "h ˈ ɑ t")
        self.assertEqual(uk_to_us("schedule", "ʃ ˈ ɛ d͡ʒ uː l"), "ʃ ˈ ɛ d͡ʒ u l")
        self.assertEqual(uk_to_us("bird", "b ˈ ɜː d"), "b ˈ ɚ d")
        self.assertEqual(uk_to_us("sphere", "s f ˈ ɪ ə"), "s f ˈ ɪ ɹ")            # a centring diphthong is a vowel and an r

    def test_the_yod(self):
        self.assertEqual(uk_to_us("new", "n j ˈ uː"), "n ˈ u")                  # dropped after an alveolar
        self.assertEqual(uk_to_us("music", "m j ˈ uː z ɪ k"), "m j ˈ u z ɪ k")   # kept elsewhere
        self.assertEqual(uk_to_us("about", "ə b ˈ a ʊ t"), "ə b ˈ a ʊ t")


@unittest.skipUnless(shutil.which("espeak-ng"), "espeak-ng is not installed")
class Espeak(unittest.TestCase):
    def test_its_habits_are_evened_out(self):
        es = f.espeak(["colour", "levels", "happy", "about"], "uk")
        self.assertEqual(" ".join(es["colour"]), "k ˈ ʌ l ə")                    # ɐ is written ə
        self.assertEqual(" ".join(es["levels"]), "l ˈ ɛ v ə l z")
        self.assertEqual(" ".join(es["happy"]), "h ˈ æ p i")                     # the happy vowel at the end
        self.assertEqual(" ".join(es["about"]), "ə b ˈ a ʊ t")                   # its one mark is a primary

    def test_a_kept_row_needs_both(self):
        # positive has only an American pronunciation on Wiktionary: the converter
        # and espeak agree on the British row, so it is kept
        self.assertEqual(us_to_uk("positive", "p ˈ ɑ z ɪ t ɪ v"), " ".join(f.espeak(["positive"], "uk")["positive"]))
        # tomato differs between the accents (American /əˈeɪ/, British /əˈɑː/):
        # the conversion keeps its American vowel, espeak says the British one,
        # the two disagree, and so nothing is kept for it
        self.assertNotEqual(us_to_uk("tomato", "t ə m ˈ e ɪ t o ʊ"), " ".join(f.espeak(["tomato"], "uk")["tomato"]))


if __name__ == "__main__":
    unittest.main()
