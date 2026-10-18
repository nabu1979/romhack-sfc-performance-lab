#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Type37->38->39 split descriptor closure and narrow dispatch repair."""
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
REVIEW=json.loads((ROOT/'source/bubble-child-reviewed-sites.json').read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
class BubbleChildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM')
        cls.source=Path(p).read_bytes() if p else None
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private ROM')
    def word(self,pc):return int.from_bytes(self.source[off(pc):off(pc)+2],'little')
    def test_one_observed_dispatch_site(self):
        self.assertEqual(REVIEW['indirect_jump'],[0x2979a])
        self.assertEqual(REVIEW['low_absolute']+REVIEW['long_wram']+REVIEW['long_control'],[])
        self.assertEqual(REVIEW['review']['dynamic_evidence']['effective'],'220000')
    def test_source_dispatch_and_near_control_exclusions(self):
        self.require_source()
        for s in REVIEW['review']['expected_sites']+REVIEW['review']['typed_exclusions']:
            b=bytes.fromhex(s['expected_hex']);self.assertEqual(self.source[off(s['pc']):off(s['pc'])+len(b)],b)
        self.assertEqual([self.word(0x2979d+i*2) for i in range(4)],REVIEW['review']['state_table']['targets'])
    def test_exact_descendant_chain_ends_without_type3a(self):
        self.require_source()
        chain=REVIEW['review']['closure']
        self.assertEqual([r['type'] for r in chain],[0x37,0x38,0x39])
        for r in chain:
            self.assertEqual(self.word(0x1b864+2*r['type']),r['entry']&0xffff)
            self.assertEqual(self.word(r['descriptor']+6),r['split_list']&0xffff)
            self.assertEqual(self.word(r['split_list']),r['child_type'])
            if r['child_count']:
                self.assertEqual(self.word(r['split_list']+2)+1,r['child_count'])
                self.assertEqual(self.word(r['split_list']+4),r['slot_begin'])
                self.assertEqual(self.word(r['split_list']+6),r['slot_end'])
        self.assertEqual(chain[-1]['child_type'],0)
        self.assertEqual(self.word(0x1b864+2*0x3a),0xe426)
    def test_both_copy_patch_and_unchanged_rom_descriptors(self):
        self.require_source()
        load=lambda f:json.loads((ROOT/'source'/f).read_text())
        expanded=load('coldboot-expanded-sites.json');expanded['indirect_jump']=sorted(set(expanded['indirect_jump'])|{0x2979a})
        rom,_=build(self.source,load('stage6-resident-sites.json'),expanded,load('coldboot-low-long-sites.json'))
        for base in (0x100000,0x200000):
            self.assertEqual(rom[base+off(0x2979a):base+off(0x2979a)+3],bytes.fromhex('6c 00 60'))
            for s in REVIEW['review']['typed_exclusions']:
                b=bytes.fromhex(s['expected_hex']);self.assertEqual(rom[base+off(s['pc']):base+off(s['pc'])+len(b)],b)
if __name__=='__main__':unittest.main()
