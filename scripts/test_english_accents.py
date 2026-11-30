#!/usr/bin/env python3
"""The rules of scripts/build_english_accents.py, on fixed cases.

  python3 scripts/test_english_accents.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_english_accents as b  # noqa: E402

US, UK = b.ACCENTS["eng-US"], b.ACCENTS["eng-UK"]


def us(ipa: str) -> list[str]:
    return b.read(ipa, US)


def uk(ipa: str) -> list[str]:
    return b.read(ipa, UK)


def entry(n: int, pos: str, *sounds: tuple[list[str], str, str | None]) -> dict:
    return {"pos": pos, "affix": False, "n": n, "sounds": [(t, i, note or "") for t, i, note in sounds]}


class Notation(unittest.TestCase):
    def test_the_stress_mark_stands_before_its_vowel(self):
        # Wiktionary puts it before the syllable, gruut glues it to the vowel
        self.assertEqual(us("/ˈkæt/"), ["k", "ˈ", "æ", "t"])
        self.assertEqual(us("/ɪkˈspɛnɪk/"), ["ɪ", "k", "s", "p", "ˈ", "ɛ", "n", "ɪ", "k"])
        self.assertEqual(b.from_gruut("ɪ k s p ˈɛ n ɪ k"), us("/ɪkˈspɛnɪk/"))

    def test_primary_stress_only(self):
        self.assertEqual(us("/ˈæbd͡ʒˌɛkt/"), ["ˈ", "æ", "b", "d͡ʒ", "ɛ", "k", "t"])
        self.assertEqual(b.from_gruut("ˈæ b d͡ʒ ˌɛ k t"), us("/ˈæbd͡ʒˌɛkt/"))
        # a form with nothing but secondary marks stays without one: a mark is
        # never promoted on a guess (13 to 27 such forms per accent)
        self.assertEqual(us("/ˌæbd͡ʒˌɛkt/"), ["æ", "b", "d͡ʒ", "ɛ", "k", "t"])

    def test_a_diphthong_is_two_tokens_from_every_source(self):
        # Wiktionary's non-syllabic mark goes, and gruut's whole diphthong splits
        self.assertEqual(us("/ˈbaʊ̯t/"), ["b", "ˈ", "a", "ʊ", "t"])
        self.assertEqual(b.from_gruut("b ˈaʊ t"), us("/ˈbaʊ̯t/"))
        self.assertEqual(us("/neɪ̯m/"), ["n", "ˈ", "e", "ɪ", "m"])
        self.assertEqual(b.from_gruut("n ˈeɪ m"), us("/neɪ̯m/"))

    def test_a_monosyllable_without_a_mark_takes_one(self):
        self.assertEqual(us("/kæt/"), ["k", "ˈ", "æ", "t"])
        self.assertEqual(uk("/kæt/"), ["k", "ˈ", "æ", "t"])
        # but not when its vowel is a bare schwa: that is a weak form
        self.assertEqual(uk("/ðə/"), ["ð", "ə"])
        self.assertEqual(uk("/wəz/"), ["w", "ə", "z"])
        # and never a word of two syllables
        self.assertEqual(us("/pɹəd͡ʒus/"), ["p", "ɹ", "ə", "d͡ʒ", "u", "s"])

    def test_optional_r_is_read_by_the_accent(self):
        self.assertEqual(us("/kɑː(ɹ)/"), ["k", "ˈ", "ɑ", "ɹ"])
        self.assertEqual(uk("/kɑː(ɹ)/"), ["k", "ˈ", "ɑː"])
        # every other optional part is said
        self.assertEqual(uk("/ˈkæm(ə)ɹə/"), ["k", "ˈ", "æ", "m", "ə", "ɹ", "ə"])

    def test_american_as_wiktionary_writes_it(self):
        self.assertEqual(us("/əˈbɔːɹɪn/"), ["ə", "b", "ˈ", "ɔ", "ɹ", "ɪ", "n"])   # no length
        self.assertEqual(us("/ˈwɝd/"), ["w", "ˈ", "ɚ", "d"])                       # one NURSE vowel: the mark says which
        self.assertEqual(us("/ˈbɛtɚ/"), us("/ˈbɛtəɹ/"))                            # ə ɹ is ɚ
        self.assertEqual(us("/ˈbɛɾɚ/"), ["b", "ˈ", "ɛ", "t", "ɚ"])                  # a flap is t
        self.assertEqual(us("/ˈbʌtn̩/"), ["b", "ˈ", "ʌ", "t", "ə", "n"])             # a syllabic consonant is ə and itself

    def test_british_as_wiktionary_writes_it(self):
        self.assertEqual(uk("/skwɛː/"), ["s", "k", "w", "ˈ", "ɛ", "ə"])            # the centring diphthong, nine times in ten
        self.assertEqual(uk("/pəː/"), ["p", "ˈ", "ɜː"])                             # a stressed əː is NURSE
        self.assertEqual(uk("/ˈsɛntəː/"), ["s", "ˈ", "ɛ", "n", "t", "ə"])           # an unstressed one is a schwa
        self.assertEqual(uk("/ˈbʌtn̩/"), ["b", "ˈ", "ʌ", "t", "ə", "n"])
        self.assertEqual(uk("/nəʊ/"), ["n", "ˈ", "ə", "ʊ"])

    def test_affricates_are_whole_however_wiktionary_wrote_them(self):
        self.assertEqual(us("/ˈbiːnˌd͡ʒaɪ/"), ["b", "ˈ", "i", "n", "d͡ʒ", "a", "ɪ"])
        self.assertEqual(us("/biːnˌdʒaɪ/"), us("/biːnˌd͡ʒaɪ/"))
        self.assertEqual(uk("/ˈwɔːt͡ʃ/"), ["w", "ˈ", "ɔː", "t͡ʃ"])

    def test_letters_that_are_not_the_symbols(self):
        self.assertEqual(us("/ɡɹɑɡ/"), us("/grɑg/"))


class EnglishPhonemesOnly(unittest.TestCase):
    def test_inventory(self):
        self.assertIsNone(b.clean(us("/ɑ̃/"), b.US_PHONEMES))            # a French nasal vowel
        self.assertIsNone(b.clean(us("/ˈkɒt/"), b.US_PHONEMES))          # ɒ is a British vowel
        self.assertIsNone(b.clean(uk("/nœf/"), b.UK_PHONEMES))           # œ is a South African one
        self.assertIsNotNone(b.clean(us("/ˈkæt/"), b.US_PHONEMES))
        self.assertIsNotNone(b.clean(uk("/ˈkɑː/"), b.UK_PHONEMES))

    def test_every_row_is_written_the_same_way(self):
        self.assertIsNone(b.clean(["k", "ˈ", "æ", "("]))
        self.assertIsNone(b.clean(["k", "́", "æ"]))                       # a stray combining mark is no token
        self.assertEqual(b.clean(["k", "ˈ", "t", "æ", "t"]), ["k", "t", "æ", "t"])   # a mark before a consonant goes
        self.assertIsNone(b.clean(["ˈ"]))
        self.assertIsNone(b.clean(["k"] * 61))


class NotationDecidesAnUnlabelledForm(unittest.TestCase):
    def test_signs(self):
        self.assertEqual(b.side(b.toks("/ˈkɑː/")), "British")
        self.assertEqual(b.side(b.toks("/ˈkɒt/")), "British")
        self.assertEqual(b.side(b.toks("/nəʊ/")), "British")
        self.assertEqual(b.side(b.toks("/ˈnɛə/")), "British")
        self.assertEqual(b.side(b.toks("/kɑɹ/")), "American")
        self.assertEqual(b.side(b.toks("/noʊ/")), "American")
        self.assertEqual(b.side(b.toks("/ˈwɝd/")), "American")
        self.assertEqual(b.side(b.toks("/ˈfæstɚ/")), "American")
        self.assertEqual(b.side(b.toks("/ˈkæt/")), "none")               # the same in both
        self.assertEqual(b.side(b.toks("/kɑː(ɹ)/")), "British")           # an optional r does not count
        self.assertEqual(b.side(b.toks("/ˈwaɪpiːoʊ/")), "American")
        self.assertEqual(b.side(b.toks("/ˈkɑːɹ/")), "both")               # an editor's mixed notation

    def test_a_form_in_the_other_notation_is_passed_over(self):
        e = entry(1, "noun", (["US"], "/pɒˈliː/", None), ([], "/ˈwɜːθ/", None))
        self.assertEqual(b.usable(e, US), ([], []))                      # British vowels under a US label
        self.assertEqual(b.usable(e, UK), ([], ["/ˈwɜːθ/"]))

    def test_an_optional_schwa_after_an_r_and_an_optional_r(self):
        # barrel: the r has a vowel after it, so it is no American sign
        self.assertEqual(b.side(b.toks("/ˈbæɹ(ə)l/")), "none")
        # car: an optional r is no sign either; the vowel says British
        self.assertEqual(b.side(b.toks("/kɑː(ɹ)/")), "British")

    def test_a_labelled_form_is_not_doubted_for_its_r(self):
        # Wiktionary labels this RP, with an r after a long vowel: the label is taken
        self.assertEqual(b.usable(entry(1, "noun", (["Received-Pronunciation"], "/ˈspəʊkspɜːɹsən/", None)), UK)[0], ["/ˈspəʊkspɜːɹsən/"])
        # the same pronunciation unlabelled shows an r after a vowel, and is not British by notation
        self.assertEqual(b.usable(entry(1, "noun", ([], "/ˈspəʊkspɜːɹsən/", None)), UK), ([], []))
        # and a British vowel under a US label is still passed over
        self.assertEqual(b.usable(entry(1, "noun", (["US"], "/pɒˈliː/", None)), US), ([], []))

    def test_england_and_southern_england_are_british(self):
        self.assertEqual(b.labelled(entry(1, "noun", (["England"], "/kɑːd/", None)), UK["labels"]), "/kɑːd/")
        self.assertEqual(b.labelled(entry(1, "verb", (["Southern-England"], "/bɪˈkʌm/", None)), UK["labels"]), "/bɪˈkʌm/")
        self.assertIsNone(b.labelled(entry(1, "verb", (["Northern-England"], "/bɪˈkʊm/", None)), UK["labels"]))


class ChoosingAmongForms(unittest.TestCase):
    def test_phonemic_before_narrow_no_note_before_a_note(self):
        e = entry(1, "noun", (["US"], "[aj]", None), (["General-American"], "/aɪ/", "rare"), (["US"], "/ʌɪ/", None))
        self.assertEqual(b.labelled(e, US["labels"]), "/ʌɪ/")

    def test_nothing_beyond_us_and_uk_before_the_rest(self):
        e = entry(1, "noun", (["Canada", "US"], "/ɑ/", None), (["US"], "/eɪ/", None))
        self.assertEqual(b.labelled(e, US["labels"]), "/eɪ/")

    def test_a_function_word_keeps_its_citation_form_and_an_article_its_weak_one(self):
        you = entry(1, "pron", (["General-American", "US"], "/jə/", "weak form"), (["General-American"], "/ju/", "strong form"))
        self.assertEqual(b.labelled(you, US["labels"]), "/ju/")
        the = entry(1, "article", (["Received-Pronunciation"], "/ðə/", "weak form before consonants"),
                    (["Received-Pronunciation"], "/ðiː/", "strong form"))
        self.assertEqual(b.labelled(the, UK["labels"]), "/ðə/")

    def test_the_names_of_letters_and_phonemes_are_not_the_word(self):
        a = entry(1, "character", (["General-American", "Received-Pronunciation", "letter", "name"], "/eɪ/", None))
        self.assertIsNone(b.labelled(a, US["labels"]))
        phoneme = entry(1, "character", (["phoneme"], "/æ/", None))
        self.assertIsNone(b.unlabelled(phoneme))

    def test_a_range_is_left_alone(self):
        self.assertIsNone(b.labelled(entry(1, "noun", (["US"], "[bæθ~bɛəθ]", None)), US["labels"]))

    def test_words_before_names_in_wiktionary_order(self):
        entries = {"x": [entry(1, "name", (["UK"], "/ɑː/", None)), entry(2, "noun", (["UK"], "/bɑː/", None))]}
        self.assertEqual(b.ordered(entries, "x")[0]["pos"], "noun")
        # unstressed is a label the lexicon does not hold against a form
        self.assertEqual(b.unlabelled(entry(1, "article", ([], "/eɪ/", "stressed form"), (["unstressed"], "/ə/", None))), "/ə/")


class StressCarriedOver(unittest.TestCase):
    def test_same_number_of_syllables(self):
        # a British row without a mark takes the stress of the American row for the word
        # (an American row carries its mark directly before its vowel)
        self.assertEqual(b.carry_stress(["ɡ", "ə", "ɹ", "ɑː", "ʒ"], ["ɡ", "ə", "ɹ", "ˈ", "ɑ", "ʒ"]), ["ɡ", "ə", "ɹ", "ˈ", "ɑː", "ʒ"])
        self.assertEqual(b.carry_stress(["ɪ", "ɡ", "z", "ɛ", "k", "ə", "n"], ["ˈ", "ɪ", "ɡ", "z", "ɛ", "k", "ə", "n"]),
                         ["ˈ", "ɪ", "ɡ", "z", "ɛ", "k", "ə", "n"])

    def test_and_where_the_accents_really_differ_it_is_wrong(self):
        # garage: British stress on the first syllable, American on the second.
        # This is the 2.9% measured on the words Wiktionary labels in both
        # accents; such rows are counted apart ("stress carried over") and
        # never passed off as attested.
        self.assertEqual(b.carry_stress(["ɡ", "æ", "ɹ", "ɪ", "d͡ʒ"], ["ɡ", "ə", "ɹ", "ˈ", "ɑ", "ʒ"]), ["ɡ", "æ", "ɹ", "ˈ", "ɪ", "d͡ʒ"])

    def test_not_across_a_different_syllable_count_or_onto_a_schwa(self):
        self.assertIsNone(b.carry_stress(["ˈ", "a", "ɪ", "ə"], ["ˈ", "a", "ɪ"]))          # three vowels against two
        self.assertIsNone(b.carry_stress(["ð", "ə"], ["ð", "ˈ", "i"]))                     # never onto a bare schwa
        self.assertIsNone(b.carry_stress(["w", "ə", "z"], ["ˈ", "w", "ʌ", "z"]))
        self.assertIsNone(b.carry_stress(["w", "ə", "z"], ["w", "ə", "z"]))                # nothing to carry
        self.assertIsNone(b.carry_stress(["ˈ", "w", "ə", "z"], ["ˈ", "w", "ʌ", "z"]))      # or onto a row that has one


class Rows(unittest.TestCase):
    def test_us_sources_in_order(self):
        entries = {"cat": [entry(1, "noun", (["US"], "/ˈkæt/", None))],
                   "shed": [entry(1, "noun", ([], "/ʃɛd/", None))],
                   "windiness": [entry(1, "noun", ([], "/ˈwɪndɪnəs/", None))]}
        gruut = {"cat": "k ˈæ t", "shed": "ʃ ˈɛ d", "brass": "b ɹ ˈæ s"}
        lex = b.build(entries, gruut, {})["eng-US"]
        self.assertEqual(lex["cat"], ("k ˈ æ t", "gruut"))                 # one dictionary first: gruut before a labelled form
        self.assertEqual(lex["shed"], ("ʃ ˈ ɛ d", "gruut"))                # and before an unlabelled form
        self.assertEqual(lex["windiness"], ("w ˈ ɪ n d ɪ n ə s", "unlabelled"))
        self.assertEqual(lex["brass"], ("b ɹ ˈ æ s", "gruut"))

    def test_uk_sources_in_order(self):
        entries = {"car": [entry(1, "noun", (["Received-Pronunciation"], "/kɑː/", None), (["US"], "/kɑɹ/", None))],
                   "windiness": [entry(1, "noun", ([], "/ˈwɪndɪnəs/", None))],
                   "aborted": [entry(1, "verb", (["US"], "/əˈbɔɹtɪd/", None), ([], "/əˈbɔɹtɪd/", None))],
                   "chihuahua": [entry(1, "noun", (["Received-Pronunciation"], "/t͡ʃɪwaʊwə/", None))]}
        gruut = {"aborted": "ə b ˈɔ ɹ t ɪ d", "chihuahua": "t͡ʃ ɪ w ˈɑ w ɑ"}   # gruut glues the mark to the vowel
        lex = b.build(entries, gruut, {})["eng-UK"]
        self.assertEqual(lex["car"], ("k ˈ ɑː", "labelled"))
        self.assertEqual(lex["windiness"], ("w ˈ ɪ n d ɪ n ə s", "unlabelled"))
        self.assertNotIn("aborted", lex)                                   # only an American pronunciation is recorded
        self.assertEqual(lex["chihuahua"], ("t͡ʃ ɪ w ˈ a ʊ w ə", "labelled, stress carried over"))

    def test_every_form_is_tried_until_one_reads_cleanly(self):
        # sale: Wiktionary's unlabelled forms are /seːl/ (no English phoneme) and then /seɪl/
        sale = {"sale": [entry(1, "noun", ([], "/seːl/", None), ([], "/seɪl/", None))]}
        self.assertEqual(b.build(sale, {}, {})["eng-UK"]["sale"], ("s ˈ e ɪ l", "unlabelled"))
        self.assertEqual(b.build(sale, {}, {})["eng-US"]["sale"], ("s ˈ e ɪ l", "unlabelled"))

    def test_the_entry_decides_before_the_form(self):
        # a: Wiktionary's entry for the article has no labelled form, the
        # entry for the pronoun has. The article comes first and wins.
        entries = {"a": [entry(1, "article", ([], "/eɪ/", "stressed form"), (["unstressed"], "/ə/", None)),
                         entry(2, "pron", (["Received-Pronunciation"], "/ʌ/", None))]}
        self.assertEqual(b.build(entries, {}, {})["eng-UK"]["a"], ("ə", "unlabelled"))
        self.assertEqual(b.build(entries, {"a": "ə"}, {})["eng-US"]["a"], ("ə", "gruut"))

    def test_a_wiktionary_form_wins_where_gruut_has_nothing(self):
        entries = {"either": [entry(1, "conj", (["General-American"], "/ˈaɪðɚ/", None), ([], "/ˈiːðɚ/", None))],
                   "windiness": [entry(1, "noun", ([], "/ˈwɪndɪnəs/", None))]}
        lex = b.build(entries, {}, {})["eng-US"]
        self.assertEqual(lex["either"], ("ˈ a ɪ ð ɚ", "labelled"))          # labelled before unlabelled
        self.assertEqual(lex["windiness"], ("w ˈ ɪ n d ɪ n ə s", "unlabelled"))

    def test_the_old_british_rows_in_british_notation_only(self):
        entries = {"out": [entry(1, "noun", (["Received-Pronunciation"], "/ˈäʊ̯t/", None))]}
        gruut, old = {"out": "ˈaʊ t", "colour": "k ˈʌ l ɚ", "color": "k ˈʌ l ɚ"}, {"out": "a w t", "colour": "k ʌ l ə", "color": "k ʌ l ɚ"}
        lex = b.build(entries, gruut, old)["eng-UK"]
        self.assertEqual(lex["colour"], ("k ˈ ʌ l ə", "WikiPron, stress carried over"))
        self.assertNotIn("color", lex)                                     # American notation
        self.assertEqual(lex["out"], ("ˈ a w t", "WikiPron"))               # ä is no English phoneme: the old row stands in

    def test_an_accent_keeps_its_own_notation_and_drops_its_rare_symbols(self):
        old_min = b.ACCENT_MIN_COUNT
        b.ACCENT_MIN_COUNT = 2
        try:
            entries = {w: [entry(i, "adv", (["Australia"], ipa, None))] for i, (w, ipa) in enumerate(
                (("no", "/nəʉ/"), ("noon", "/nəʉn/"), ("price", "/ˈpɹɑ̟ɪs/")))}
            lex = b.build(entries, {}, {})["eng-AU"]
        finally:
            b.ACCENT_MIN_COUNT = old_min
        self.assertEqual(lex["no"], ("n ˈ ə ʉ", "labelled"))                 # the accent's own vowels, stress as everywhere
        self.assertNotIn("price", lex)                                     # ɑ̟ occurs once: not kept
        self.assertNotIn("no", b.build(entries, {}, {})["eng-US"])         # and none of it is American

    def test_canada_shares_the_american_nurse_vowel(self):
        ca = b.ACCENTS["eng-CA"]
        self.assertEqual(b.read("/ɡɜɹl/", ca), ["ɡ", "ˈ", "ɚ", "l"])
        self.assertEqual(b.read("/ˈkænədə/", ca), ["k", "ˈ", "æ", "n", "ə", "d", "ə"])   # and nothing else of the American rules


class TheOldBritishLexicon(unittest.TestCase):
    def test_why_a_word_has_no_row(self):
        entries = {"abortion": [entry(1, "noun", (["General-American"], "/əˈbɔɹʃən/", None))],
                   "colour": [],
                   "vernissage": [entry(1, "noun", (["Received-Pronunciation"], "/vɛːnɪˈsɑːʒ/", None))]}
        old = {"abortion": "ə b ɔ ɹ ʃ ə n", "colour": "k ʌ l ə", "vernissage": "v ɛ ə n ɪ s ɑː ʒ"}
        lex = {"vernissage": ("v ɛ ə n ɪ s ˈ ɑː ʒ", "labelled"), "house": ("h ˈ a ʊ s", "labelled")}
        self.assertEqual(b.without_a_row(old, lex, entries),
                         [("abortion", "only an American pronunciation is recorded"), ("colour", "no pronunciation in Wiktionary's dump")])


class Words(unittest.TestCase):
    def test_keys_and_what_is_not_a_word(self):
        self.assertEqual(b.key("Beyoncé"), "beyoncé")
        self.assertEqual(b.key("Poland"), "poland")
        self.assertTrue(b.latin_word("bjørnsson"))
        self.assertTrue(b.latin_word("caitríona"))
        self.assertFalse(b.latin_word("α"))
        self.assertFalse(b.latin_word("абв"))


if __name__ == "__main__":
    unittest.main()
