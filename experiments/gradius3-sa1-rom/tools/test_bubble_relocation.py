#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded static bubble candidate tests; no emulator or integrated-fix claim."""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT = Path(__file__).resolve().parents[1]
REVIEW = json.loads((ROOT / 'source/bubble-reviewed-sites.json').read_text())
KINDS = ('low_absolute', 'long_wram', 'indirect_jump', 'long_control')
def off(pc):
    return (pc >> 16) * 0x8000 + (pc & 0x7fff)
def verify_source(source):
    for site in REVIEW['review']['expected_sites'] + REVIEW['review']['unchanged_typed_reads']:
        expected = bytes.fromhex(site['expected_hex'])
        if source[off(site['pc']):off(site['pc']) + len(expected)] != expected:
            raise AssertionError(f"Source instruction mismatch at {site['pc']:06X}")
def candidate_expanded():
    expanded = json.loads((ROOT / 'source/coldboot-expanded-sites.json').read_text())
    return {k: sorted(set(expanded.get(k, [])) | set(REVIEW[k])) for k in KINDS}
class BubbleRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM')
        cls.source = Path(path).read_bytes() if path else None
        cls.rom = None
        if cls.source is not None:
            verify_source(cls.source)
            inventory = json.loads((ROOT / 'source/stage6-resident-sites.json').read_text())
            low = json.loads((ROOT / 'source/coldboot-low-long-sites.json').read_text())
            cls.rom, _ = build(cls.source, inventory, candidate_expanded(), low)
    def require_source(self):
        if self.source is None:
            self.skipTest('Set SFC_OWNER_SOURCE to the matching private source ROM')
    def test_inventory_is_typed_unique_and_bounded(self):
        sites = REVIEW['review']['expected_sites']
        self.assertEqual(len(sites), 24)
        self.assertEqual(len({s['pc'] for s in sites}), 24)
        for kind in KINDS:
            self.assertEqual(REVIEW[kind], sorted(s['pc'] for s in sites if s['kind'] == kind))
        ranges = REVIEW['review']['decoded_ranges']
        for s in sites:
            self.assertTrue(any(r['start'] <= s['pc'] < r['end_exclusive'] for r in ranges))
            old = bytes.fromhex(s['expected_hex']); new = bytes.fromhex(s['replacement_hex'])
            self.assertEqual(old[0], new[0])
            delta = 0x200000 if s['kind'] == 'long_control' else 0x6000
            self.assertEqual(int.from_bytes(new[1:], 'little') - int.from_bytes(old[1:], 'little'), delta)
    def test_rom_descriptor_and_occupancy_reads_are_excluded(self):
        sites = {s['pc'] for s in REVIEW['review']['expected_sites']}
        exclusions = REVIEW['review']['unchanged_typed_reads']
        self.assertTrue(exclusions)
        self.assertTrue(sites.isdisjoint(s['pc'] for s in exclusions))
        self.assertTrue({0x297ab, 0x297b0, 0x297b5, 0x297ba, 0x29936, 0x2993f, 0x29946, 0x2994d} <= {s['pc'] for s in exclusions})
        self.assertTrue({0x29821, 0x2982b, 0x298ae, 0x298bd} <= {s['pc'] for s in exclusions})
    def test_call_closure_has_existing_helpers_or_reviewed_target(self):
        for call in REVIEW['review']['call_closure']:
            self.assertTrue(call['existing_relocated_callers'] > 0 or call['target'] == 0x299c9)
    def test_exact_source_and_stage2_dispatch(self):
        self.require_source()
        self.assertEqual(hashlib.sha256(self.source).hexdigest(), REVIEW['review']['source_sha256'])
        verify_source(self.source)
        word = lambda pc: int.from_bytes(self.source[off(pc):off(pc)+2], 'little')
        self.assertEqual(word(0x1ae4a), 0xbbe8)
        self.assertEqual(word(0x1b864 + 0x37 * 2), 0x9754)
        self.assertEqual(word(0x1b864 + 0x38 * 2), 0x9771)
        self.assertEqual([self.source[off(pc)+3] & 0x7f for pc in REVIEW['review']['known_spawn_descriptor_sites']], [0x38, 0x38, 0x37, 0x37])
    def test_candidate_changes_only_typed_operands_in_each_copy(self):
        self.require_source()
        for s in REVIEW['review']['expected_sites']:
            for base in (0x100000, 0x200000):
                expected = bytes.fromhex(s['expected_hex'] if base == 0x100000 and s['kind'] == 'long_control' else s['replacement_hex'])
                at = base + off(s['pc'])
                self.assertEqual(self.rom[at:at+len(expected)], expected, (hex(s['pc']), hex(base)))
        for s in REVIEW['review']['unchanged_typed_reads']:
            expected = bytes.fromhex(s['expected_hex'])
            for base in (0x100000, 0x200000):
                at = base + off(s['pc'])
                self.assertEqual(self.rom[at:at+len(expected)], expected)
    def test_dbr_changes_are_narrow_and_already_present(self):
        self.require_source()
        for pc in REVIEW['review']['already_translated_dbr_constructors']:
            self.assertEqual(self.source[off(pc):off(pc)+4], bytes.fromhex('a9 7e 48 ab'))
            for base in (0x100000, 0x200000):
                self.assertEqual(self.rom[base+off(pc):base+off(pc)+4], bytes.fromhex('a9 40 48 ab'))
    def test_separate_animation_source_chain_and_typed_bank_words(self):
        self.require_source()
        a = REVIEW['review']['separate_animation_candidate']
        word = lambda pc: int.from_bytes(self.source[off(pc):off(pc)+2], 'little')
        self.assertEqual(self.source[off(a['stage_script_event']):off(a['stage_script_event'])+4], bytes.fromhex('08 2a 23 04'))
        self.assertEqual(word(a['descriptor_pointer_site']), a['descriptor'] & 0xffff)
        self.assertEqual(word(a['descriptor']), 2)
        self.assertEqual(word(a['descriptor']+2), a['animation_script'] & 0xffff)
        for i, (record, bank_pc, source_offset) in enumerate(zip(a['record_pointers'], a['bank_byte_sites'], a['source_offsets'])):
            self.assertEqual(word(a['animation_script']+4+2*i), record & 0xffff)
            self.assertEqual(bank_pc, record+8)
            self.assertEqual(self.source[off(bank_pc)], 0x7f)
            self.assertEqual(word(record+6), source_offset)
            self.assertEqual(word(record+4), a['destination_vram'])
            self.assertEqual(word(record+9), a['byte_count'])
        self.assertEqual(self.source[off(a['reader_pc']):off(a['reader_pc'])+7], bytes.fromhex(a['reader_expected_hex']))
    def test_tampered_source_rejected_at_each_reviewed_instruction(self):
        self.require_source()
        for s in REVIEW['review']['expected_sites']:
            modified = bytearray(self.source)
            modified[off(s['pc'])] ^= 1
            with self.assertRaisesRegex(AssertionError, 'Source instruction mismatch'):
                verify_source(modified)
if __name__ == '__main__':
    unittest.main()
