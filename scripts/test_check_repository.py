#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import tempfile
import unittest
from pathlib import Path
from check_repository import anchors, check, local_target, slug, without_fences


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
    def put(self, path, text):
        p = self.root/path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text); return p
    def run_check(self): return check(self.root, required=[])
    def test_valid_relative_and_heading(self):
        self.put('README.md', '[docs](docs/a.md#日本語-見出し)')
        self.put('docs/a.md', '# 日本語 見出し\n'); self.assertTrue(self.run_check()['passed'])
    def test_missing_target_rejected(self):
        self.put('README.md', '[x](missing.md)'); self.assertFalse(self.run_check()['passed'])
    def test_missing_heading_rejected(self):
        self.put('README.md', '# Present\n[x](#absent)'); self.assertFalse(self.run_check()['passed'])
    def test_fenced_example_not_link(self):
        self.put('README.md', '```md\n[x](missing.md)\n```\n'); self.assertTrue(self.run_check()['passed'])
    def test_duplicate_heading(self):
        self.assertEqual(anchors('# A\n# A\n# A'), {'a', 'a-1', 'a-2'})
    def test_explicit_anchor(self):
        self.put('README.md', '<a id="manual"></a>\n[x](#manual)'); self.assertTrue(self.run_check()['passed'])
    def test_external_and_pinned_are_not_current_tree(self):
        self.put('README.md', '[x](https://example.org/no) [h](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/123/old.md)')
        self.assertEqual(self.run_check()['local_links_checked'], 0)
    def test_main_link_is_checked(self):
        self.put('README.md', '[x](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/main/missing.md)')
        self.assertFalse(self.run_check()['passed'])
    def test_escape_rejected(self):
        self.put('README.md', '[x](../external.md)'); self.assertEqual(self.run_check()['errors'][0]['error'], 'link escapes repository')
    def test_rom_suffix_rejected(self):
        self.put('game.sfc', 'not a ROM'); self.assertFalse(self.run_check()['passed'])
    def test_required_file(self):
        self.assertFalse(check(self.root, required=['README.md'])['passed'])
    def test_percent_encoded_target(self):
        self.put('README.md', '[x](a%20b.md#title)'); self.put('a b.md', '# Title'); self.assertTrue(self.run_check()['passed'])
    def test_ignored_private_directory(self):
        self.put('private/game.sfc', 'private output'); self.assertTrue(self.run_check()['passed'])
    def test_tilde_fence(self):
        self.assertEqual(without_fences('~~~\n# Ignore\n~~~\n# Keep'), '\n\n\n# Keep')
    def test_slug_punctuation(self):
        self.assertEqual(slug('`tools` / code: 条件'), 'tools--code-条件')


if __name__ == '__main__': unittest.main()
