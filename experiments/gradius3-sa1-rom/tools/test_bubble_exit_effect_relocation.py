#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded late-bubble type42 initialization call and ROM/DP exclusions."""
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
REVIEW=json.loads((ROOT/'source/bubble-exit-effect-reviewed-sites.json').read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
class BubbleExitEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM')
        cls.source=Path(p).read_bytes() if p else None
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private ROM')
        self.assertEqual(hashlib.sha256(self.source).hexdigest(),REVIEW['review']['source_sha256'])
    def test_exact_single_site_and_dynamic_edge_count(self):
        self.assertEqual(REVIEW['long_control'],[0x28584])
        self.assertEqual(REVIEW['low_absolute']+REVIEW['long_wram']+REVIEW['indirect_jump'],[])
        d=REVIEW['review']['dynamic_evidence']
        self.assertEqual((d['executions'],d['distinct_escape_edges']),(9,17))
        self.assertEqual(int(d['helper_return_y'],16)//2,0x42)
    def test_source_bytes_and_dispatch(self):
        self.require_source();r=REVIEW['review']
        for s in r['expected_sites']+r['typed_exclusions']+r['already_relocated_closure']:
            b=bytes.fromhex(s['expected_hex']);self.assertEqual(self.source[off(s['pc']):off(s['pc'])+len(b)],b)
        for d in r['dispatch']:
            o=off(0x1b864+2*d['type']);self.assertEqual(int.from_bytes(self.source[o:o+2],'little'),d['handler']&65535)
        h=r['helper'];self.assertEqual(self.source[off(h['begin']):off(h['end_exclusive'])],bytes.fromhex(h['expected_hex']))
    def test_helper_is_exact_dp_rom_leaf(self):
        # Decode the entire 17-instruction helper, not a byte-value search that
        # could mistake an operand for a branch or another opcode.
        h=bytes.fromhex(REVIEW['review']['helper']['expected_hex'])
        expected=[(0xb5,2),(0x0a,1),(0xa8,1),(0xb9,3),(0x95,2),(0xb9,3),(0x95,2),(0xb9,3),(0x29,3),(0x95,2),(0xb9,3),(0x29,3),(0x95,2),(0xb9,3),(0x95,2),(0xf6,2),(0x6b,1)]
        pos=0
        for opcode,length in expected:self.assertEqual(h[pos],opcode);pos+=length
        self.assertEqual(pos,len(h))
    def test_both_resident_calls_and_unchanged_helper(self):
        self.require_source();r=REVIEW['review'];load=lambda f:json.loads((ROOT/'source'/f).read_text())
        expanded=load('coldboot-expanded-sites.json')
        for s in r['already_relocated_closure']:self.assertIn(s['pc'],expanded['long_control'])
        expanded['long_control']=sorted(set(expanded['long_control'])|set(REVIEW['long_control']))
        rom,_=build(self.source,load('stage6-resident-sites.json'),expanded,load('coldboot-low-long-sites.json'))
        for base,key in [(0x100000,'scpu_replacement_hex'),(0x200000,'sa1_replacement_hex')]:
            for s in r['expected_sites']:
                o=base+off(s['pc']);self.assertEqual(rom[o:o+4],bytes.fromhex(s[key]))
            for s in r['typed_exclusions']:
                b=bytes.fromhex(s['expected_hex']);o=base+off(s['pc']);self.assertEqual(rom[o:o+len(b)],b)
            h=r['helper'];o=base+off(h['begin']);b=bytes.fromhex(h['expected_hex']);self.assertEqual(rom[o:o+len(b)],b)
            for s in r['already_relocated_closure']:
                o=base+off(s['pc']);self.assertEqual(int.from_bytes(rom[o+1:o+4],'little'),s['target']+(0x200000 if base==0x200000 else 0))
if __name__=='__main__':unittest.main()
