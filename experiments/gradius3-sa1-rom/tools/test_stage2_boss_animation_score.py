#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Boss type4 DMA and score comparison closure, including SCPU remapping."""
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
REVIEW=json.loads((ROOT/'source/stage2-boss-animation-score-reviewed-sites.json').read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
class BossAnimationScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM');cls.source=Path(p).read_bytes() if p else None
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private ROM')
        self.assertEqual(hashlib.sha256(self.source).hexdigest(),REVIEW['review']['source_sha256'])
    def test_exact_bounded_inventory(self):
        self.assertEqual(REVIEW['low_absolute'],[0x8d18,0x8d1e,0x8d47,0x8d4a,0x8d4f,0x8d52,0x8d55,0x8d58,0xa02e,0xa039])
        self.assertEqual(REVIEW['long_wram'],[0xa043,0xa04a,0xa051,0xa058,0xa05f,0xa066])
        self.assertEqual(REVIEW['indirect_jump']+REVIEW['long_control'],[])
    def test_source_and_type4_dispatch(self):
        self.require_source();r=REVIEW['review']
        for s in r['expected_sites']+r['typed_exclusions']+[r['typed_bank_constructor']]:
            b=bytes.fromhex(s['expected_hex']);o=off(s['pc']);self.assertEqual(self.source[o:o+len(b)],b)
        a=r['animation_entry'];o=off(a['dispatch_table_site']);self.assertEqual(int.from_bytes(self.source[o:o+2],'little'),a['target'])
        o=off(a['descriptor']);self.assertEqual(self.source[o:o+2],bytes.fromhex('04 00'))
        self.assertEqual(self.source[off(0xa02e):off(0xa074)],bytes.fromhex(a['body_expected_hex']))
    def test_width_and_bcd_control(self):
        self.require_source()
        self.assertEqual(self.source[off(0x8cdf):off(0x8cdf)+4],bytes.fromhex('c2 10 c2 20'))
        self.assertEqual(self.source[off(0x8d0f)],0xd8)
        self.assertEqual(self.source[off(0xa05c):off(0xa05c)+3],bytes.fromhex('a9 7f 00'))
        # The closed animation routine has no SEP/REP instruction: its M16
        # context is preserved through the constructor and queue stores.
        self.assertEqual(REVIEW['review']['dynamic_evidence'][0]['p'],'04')
    def candidate(self):
        load=lambda f:json.loads((ROOT/'source'/f).read_text())
        inv=load('stage6-resident-sites.json');expanded=load('coldboot-expanded-sites.json')
        for k,v in REVIEW['review']['already_reviewed_dependencies'].items():
            for pc in v:self.assertIn(pc,set(inv[k])|set(expanded[k]))
        for k in ['low_absolute','long_wram','indirect_jump','long_control']:expanded[k]=sorted(set(expanded[k])|set(REVIEW[k]))
        return build(self.source,inv,expanded,load('coldboot-low-long-sites.json'))[0]
    def test_mapped_scpu_and_sa1_copy_while_boot_and_rom_reads_unchanged(self):
        self.require_source();r=REVIEW['review'];rom=self.candidate()
        for s in r['expected_sites']:
            old=bytes.fromhex(s['expected_hex']);new=bytes.fromhex(s['replacement_hex']);o=off(s['pc'])
            self.assertEqual(rom[o:o+len(old)],old,'Boot copy must retain original memory model')
            for base in [0x100000,0x200000]:self.assertEqual(rom[base+o:base+o+len(new)],new)
        for s in r['typed_exclusions']:
            b=bytes.fromhex(s['expected_hex']);o=off(s['pc'])
            for base in [0,0x100000,0x200000]:self.assertEqual(rom[base+o:base+o+len(b)],b)
        self.assertEqual(r['mapping_evidence']['runtime_physical_offset'],0x100000+off(0xa02e))
        self.assertIn('0x2220,0x81',(ROOT/'tools/build_coldboot_resident.py').read_text())
    def test_production_typed_bank_constructor_both_copies(self):
        self.require_source();rom=self.candidate();s=REVIEW['review']['typed_bank_constructor'];o=off(s['pc'])
        old=bytes.fromhex(s['expected_hex']);new=bytes.fromhex(s['replacement_hex'])
        self.assertEqual(rom[o:o+3],old)
        for base in [0x100000,0x200000]:self.assertEqual(rom[base+o:base+o+3],new,'Parent must integrate exact typed A05C bank constructor')
if __name__=='__main__':unittest.main()
