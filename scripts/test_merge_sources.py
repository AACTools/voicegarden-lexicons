#!/usr/bin/env python3
"""The multi-word key rule of scripts/merge_sources.py, on fixed cases.

  python3 scripts/test_merge_sources.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import merge_sources as m  # noqa: E402

NBSP = chr(0xa0)

# a kaikki extraction, as the merge reads it
KAIKKI = ("agahdar kirin\ta ɡ a h d a ɾ k ɪ ɾ ɪ n\n"     # a light-verb construction: no
          "heval\th ɛ v a l\n"
          "A Di Đà\tʔ aː 1 z i 1 ʔ ɗ aː 2\n"               # a name in three tokens: no
          "kurd\tk u ɾ d\n")


class MultiWordKeys(unittest.TestCase):
    def staging(self, tmp: str, lang: str = "ku", **files: str) -> Path:
        d = Path(tmp) / "staging" / lang
        d.mkdir(parents=True)
        for name, text in files.items():
            (d / name).write_text(text, encoding="utf-8")
        return d

    def test_phrase_keys_never_enter_the_lexicon(self):
        with tempfile.TemporaryDirectory() as tmp:
            merged, report = m.assemble(self.staging(tmp, **{"kaikki.tsv": KAIKKI}), "kaikki-only")
        self.assertEqual(sorted(merged), ["heval", "kurd"])
        self.assertEqual(report["counts"]["phrase_keys"], 2)
        self.assertEqual(report["note"], "kaikki-only; phrase keys dropped: 2")

    def test_any_whitespace_goes_and_a_hyphen_stays(self):
        source = f"di{NBSP}ere\td i ɛ ɾ ɛ\nself-aware\ts ɛ l f ə w ɛ ɾ\n"
        with tempfile.TemporaryDirectory() as tmp:
            merged, report = m.assemble(self.staging(tmp, **{"kaikki.tsv": source}), "kaikki-only")
        self.assertEqual(sorted(merged), ["self-aware"])
        self.assertEqual(report["counts"]["phrase_keys"], 1)

    def test_manual_cannot_put_one_back(self):
        manual = "agahdar kirin\ta\nheval\th ɛ v ɑː l\n"
        with tempfile.TemporaryDirectory() as tmp:
            merged, report = m.assemble(self.staging(tmp, **{"kaikki.tsv": KAIKKI, "manual.tsv": manual}),
                                        "kaikki-only")
        self.assertEqual(sorted(merged), ["heval", "kurd"])
        self.assertEqual(merged["heval"], "h ɛ v ɑː l")        # the override still wins
        self.assertEqual(report["counts"]["phrase_keys"], 3)   # two in kaikki, one in manual

    def test_a_fill_and_a_kept_row_cannot_bring_one_in(self):
        files = {"wikipron.tsv": "kurd\tk u ɾ d\n",
                 "kaikki.tsv": "heval\th ɛ v a l\nasteng kirin\ta s t ɛ ŋ ɡ\n",
                 "kept.tsv": f"li{NBSP}vir\tl i v ɪ ɾ\n"}
        with tempfile.TemporaryDirectory() as tmp:
            merged, report = m.assemble(self.staging(tmp, **files), "wikipron-only")
        self.assertEqual(sorted(merged), ["heval", "kurd"])
        self.assertEqual(report["counts"]["phrase_keys"], 2)

    def test_each_folder_counts_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, _ = m.assemble(self.staging(tmp, **{"kaikki.tsv": KAIKKI}), "kaikki-only")
            other = self.staging(tmp, lang="zz", **{"wikipron.tsv": "kurd\tk u ɾ d\nheval\th ɛ v a l\n"})
            merged, report = m.assemble(other, "wikipron-only")
        self.assertEqual(sorted(first), ["heval", "kurd"])
        self.assertEqual(sorted(merged), ["heval", "kurd"])
        self.assertNotIn("phrase_keys", report["counts"])
        self.assertEqual(report["note"], "wikipron-only")

    def test_the_command_writes_the_file_and_the_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.staging(tmp, **{"kaikki.tsv": KAIKKI})
            r = subprocess.run([sys.executable, m.__file__, "ku", "--staging", str(Path(tmp) / "staging")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("multi-word keys dropped: 2 rows", r.stdout)
            self.assertEqual((d / "merged.tsv").read_text(encoding="utf-8"),
                             "heval\th ɛ v a l\nkurd\tk u ɾ d\n")
            self.assertEqual((d / "merge-strategy.txt").read_text(encoding="utf-8"),
                             "kaikki-only; phrase keys dropped: 2\n")


if __name__ == "__main__":
    unittest.main()
