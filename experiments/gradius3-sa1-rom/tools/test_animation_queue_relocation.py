#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exact typed queue-store tests including later bank-reader hook overlap."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from build_coldboot_resident import build
from animation_bank_adapter import install, helper_bytes
ROOT = Path(__file__).resolve().parents[1]
REVIEW = json.loads((ROOT/'source/animation-queue-reviewed-sites.json').read_text())
def off(pc): return (pc >> 16) * 0x8000 + (pc & 0x7fff)
def verify_source(source):
    for s in REVIEW['review']['expected_sites'] + REVIEW['review']['unchanged_typed_reads']:
        expected = bytes.fromhex(s['expected_hex'])
        if source[off(s['pc']):off(s['pc'])+len(expected)] != expected:
            raise AssertionError(f"Source instruction mismatch at {s['pc']:06X}")
class AnimationQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM')
        cls.source = Path(path).read_bytes() if path else None
        if cls.source is None: return
        load = lambda f: json.loads((ROOT/'source'/f).read_text())
        expanded = load('coldboot-expanded-sites.json')
        expanded['long_wram'] = sorted(set(expanded['long_wram']) | set(REVIEW['long_wram']))
        with patch('animation_bank_adapter.install', return_value=None):
            cls.pre,_ = build(cls.source,load('stage6-resident-sites.json'),expanded,load('coldboot-low-long-sites.json'))
        cls.post = bytearray(cls.pre)
        def put(pc,b,base=0): cls.post[base+off(pc):base+off(pc)+len(b)] = b
        install(cls.source,cls.post,put,off)
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to private matching ROM')
    def test_six_exact_typed_stores(self):
        self.assertEqual(REVIEW['long_wram'],[0x9fb2,0x9fb9,0x9fc0,0x9fc7,0x9fce,0x9fd5])
        self.assertEqual(REVIEW['low_absolute']+REVIEW['indirect_jump']+REVIEW['long_control'],[])
        self.assertEqual([s['operand'] for s in REVIEW['review']['expected_sites']], [0x7e0000,0x7e0002,0x7e0004,0x7e0006,0x7e0008,0x7e0009])
        for s in REVIEW['review']['expected_sites']:
            old=bytes.fromhex(s['expected_hex']);new=bytes.fromhex(s['replacement_hex'])
            self.assertEqual(old[:3],new[:3]);self.assertEqual((old[0],old[3],new[3]),(0x9f,0x7e,0x40))
    def test_dynamic_evidence_covers_each_store(self):
        rows=REVIEW['review']['dynamic_evidence']['contexts']
        self.assertEqual({int(r['pc'],16) for r in rows},set(REVIEW['long_wram']))
        for r in rows:
            self.assertEqual((r['p'],r['dbr'],r['d'],r['mode']),('4','1','6000','absoluteLongX'))
            self.assertEqual(int(r['count']),46)
            addresses=[int(a,16) for a in r['effective'].split(',') if a]
            self.assertTrue(all(a >> 16 == 0x7e for a in addresses))
    def test_source_and_mutation_rejection(self):
        self.require_source();verify_source(self.source)
        for s in REVIEW['review']['expected_sites']:
            b=bytearray(self.source);b[off(s['pc'])+3]^=1
            with self.assertRaisesRegex(AssertionError,'Source instruction mismatch'):verify_source(b)
    def test_both_copies_relocate_all_six_before_bank_hook(self):
        self.require_source()
        for s in REVIEW['review']['expected_sites']:
            for base in (0x100000,0x200000):
                self.assertEqual(self.pre[base+off(s['pc']):base+off(s['pc'])+4],bytes.fromhex(s['replacement_hex']))
        for s in REVIEW['review']['unchanged_typed_reads']:
            for base in (0x100000,0x200000):
                self.assertEqual(self.pre[base+off(s['pc']):base+off(s['pc'])+3],bytes.fromhex(s['expected_hex']))
    def test_final_hook_supersedes_only_bank_store(self):
        self.require_source()
        for s in REVIEW['review']['expected_sites']:
            if s['pc']==0x9fce:continue
            for base in (0x100000,0x200000):
                self.assertEqual(self.post[base+off(s['pc']):base+off(s['pc'])+4],bytes.fromhex(s['replacement_hex']))
        for base,bank in ((0x100000,0x11),(0x200000,0x31)):
            self.assertEqual(self.post[base+off(0x9fcb):base+off(0x9fcb)+7],bytes([0x22,0,0x94,bank,0xea,0xea,0xea]))
            self.assertEqual(self.post[base+off(0x119400):base+off(0x119400)+26],helper_bytes())
        self.assertIn(bytes.fromhex('9f 08 00 40'),helper_bytes())
if __name__=='__main__':unittest.main()
