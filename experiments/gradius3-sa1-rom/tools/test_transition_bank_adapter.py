"""Regression: either CPU may construct a graphics destination in shared BW-RAM."""
import json
import os
from pathlib import Path
import unittest

from build_coldboot_resident import build

ROOT = Path(__file__).resolve().parents[1]
HELPER = bytes.fromhex('08 bf 00 00 01 c9 7e 90 07 c9 80 b0 03 38 e9 3e 28 09 00 6b')


class TransitionBankAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('SFC_OWNER_SOURCE')
        cls.source = Path(path).read_bytes() if path else None
        if cls.source is not None:
            def read(name):
                return json.loads((ROOT / 'source' / name).read_text())
            cls.rom, _ = build(cls.source, read('stage6-resident-sites.json'),
                               read('coldboot-expanded-sites.json'), read('coldboot-low-long-sites.json'))

    def require_source(self):
        if self.source is None:
            self.skipTest('Matching private source required via SFC_OWNER_SOURCE')

    def test_both_producers_call_same_typed_adapter(self):
        self.require_source()
        for pc in [0x98C4, 0x98EE]:
            at = pc & 0x7FFF
            self.assertEqual(self.source[at:at+4], bytes.fromhex('bf 00 00 01'))
            for base in [0x100000, 0x200000]:
                with self.subTest(pc=f'{pc:06X}', base=base):
                    self.assertEqual(self.rom[base+at:base+at+4], bytes.fromhex('22 00 8b 11'))

    def test_exact_helper_and_descriptor_preservation(self):
        self.require_source()
        self.assertEqual(len(HELPER), 0x14)
        self.assertEqual(self.rom[0x188B00:0x188B14], HELPER)
        self.assertEqual(self.source[0xAADC:0xAAE2], bytes.fromhex('00 a0 7e 3b ab 03'))
        for base in [0, 0x100000, 0x200000]:
            self.assertEqual(self.rom[base+0xAADC:base+0xAB04], self.source[0xAADC:0xAB04])

    def test_exact_observer_allowance_without_generalized_bank(self):
        prior = ('(pc>=0x208000&&pc<0x300000&&(pc&0x8000))'
                 '||(pc>=0x118400&&pc<0x11841e)'
                 '||(pc>=0x319000&&pc<0x319300)'
                 '||(pc>=0x319400&&pc<0x31941a)')
        added = '||(pc>=0x118b00&&pc<0x118b14)'
        for name in ['coldboot-resident-harness.cpp', 'transition-diagnostic-harness.cpp']:
            text = (ROOT / 'source' / name).read_text()
            line = next(line for line in text.splitlines() if line.startswith('static void auditSA1('))
            allow = line.split('if(!(', 1)[1].split(')){sa1_escape', 1)[0]
            with self.subTest(harness=name):
                self.assertEqual(allow.count(added), 1)
                self.assertEqual(allow.replace(added, ''), prior)

    def test_diagnostic_forcing_remains_separate(self):
        production = (ROOT / 'source/coldboot-resident-harness.cpp').read_text()
        diagnostic = (ROOT / 'source/transition-diagnostic-harness.cpp').read_text()
        self.assertNotEqual(production, diagnostic)
        # The observer change must not turn production into the diagnostic harness.
        self.assertNotIn('SFC_DIAGNOSTIC_TRANSITION', production)
        self.assertIn('SFC_DIAGNOSTIC_TRANSITION', diagnostic)
        self.assertIn('b[0xce]=1;b[0xcf]=0;', diagnostic)


if __name__ == '__main__':
    unittest.main()
