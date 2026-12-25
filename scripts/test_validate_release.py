#!/usr/bin/env python3
"""The `phones` check of scripts/validate_release.py, on a bundle made in a temporary directory.

  python3 scripts/test_validate_release.py
"""
from __future__ import annotations

import hashlib
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_release as v  # noqa: E402

# a stress mark as a token of its own, an affricate as one token
LEXICON = "cat\tk ˈ æ t\nchat\tʃ æ t\ncatch\tk ˈ æ t͡ʃ\n"
TOKENS = sorted({t for line in LEXICON.splitlines() for t in line.split("\t")[1].split()})


def bundle(dist: Path, lexicon: str = LEXICON) -> dict:
    """A minimal bundle of the base tier, and its manifest entry."""
    path = dist / "xx.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        for name, text in (("lexicon.txt", lexicon), ("NOTICE", "voicegarden-lexicons xx\nlicense: CC BY-SA 4.0\n")):
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return {"lang": "xx", "bcp47": "xx", "entries": len(lexicon.splitlines()), "license": "CC-BY-SA-4.0",
            "file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "phonetisaurus": None}


class PhonesField(unittest.TestCase):
    def errors(self, entry: dict, lexicon: str = LEXICON) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            made = bundle(dist, lexicon)
            made.update(entry)
            return v.check_bundles({"languages": [made]}, dist)[0]

    def test_every_token_of_the_lexicon_passes(self):
        self.assertEqual(self.errors({"phones": TOKENS}), [])
        self.assertEqual(TOKENS, ["k", "t", "t͡ʃ", "æ", "ʃ", "ˈ"])     # sorted by code point

    def test_a_token_left_out_is_reported(self):
        errs = self.errors({"phones": [t for t in TOKENS if t != "ˈ"]})
        self.assertEqual(len(errs), 1)
        self.assertIn("phones is not the lexicon's tokens: 1 of the lexicon's are missing, 0 are not in it", errs[0])

    def test_a_token_the_lexicon_never_uses_is_reported(self):
        errs = self.errors({"phones": [*TOKENS, "q"]})
        self.assertEqual(len(errs), 1)
        self.assertIn("0 of the lexicon's are missing, 1 are not in it", errs[0])

    def test_the_order_is_part_of_the_field(self):
        self.assertEqual(len(self.errors({"phones": TOKENS[::-1]})), 1)

    def test_an_entry_without_the_field_is_reported(self):
        errs = self.errors({})
        self.assertEqual(errs, ["xx: manifest entry carries no phones"])

    def test_a_malformed_lexicon_is_reported_once_for_itself(self):
        errs = self.errors({"phones": TOKENS, "entries": 1}, "cat\tk ˈ æ t\nbroken line\nchat\tʃ æ t\n")
        self.assertEqual(errs, ["xx: malformed lexicon line 2"])

    def test_a_bundle_with_a_phrase_key_still_checks_its_phones(self):
        errs = self.errors({"phones": TOKENS, "entries": 4}, LEXICON + "the cat\tð ə k ˈ æ t\n")
        self.assertTrue(any("multi-word key" in e for e in errs))
        self.assertTrue(any("phones is not the lexicon's tokens: 2 of the lexicon's are missing" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
