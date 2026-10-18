#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Static later-stage2 type36 reachability and exact typed relocation proposal."""
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
REVIEW=json.loads((ROOT/'source/bubble-ancestor-reviewed-sites.json').read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
class BubbleAncestorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM');cls.source=Path(p).read_bytes() if p else None
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private ROM')
    def word(self,pc):return int.from_bytes(self.source[off(pc):off(pc)+2],'little')
    def test_two_stage2_script_spawns_with_exact_thresholds(self):
        self.require_source()
        self.assertEqual(self.word(0x1ae4a),0xbbe8)
        self.assertEqual(self.word(0x1ae4c),0xbe2e)
        events=REVIEW['review']['spawn_events']
        for e in events:
            self.assertTrue(0x1bbe8<=e['pc']<0x1be2e)
            self.assertEqual(self.source[off(e['pc']):off(e['pc'])+4],bytes.fromhex(e['expected_hex']))
            x=self.word(e['pc']);v=self.word(e['pc']+2)
            self.assertEqual(v&3,e['kind']);self.assertEqual(v>>8&127,e['type'])
            self.assertEqual((x&0xffc0)//8,e['world_x'])
            self.assertEqual(e['world_x']-0x128,e['timer_threshold_exclusive'])
            self.assertEqual(e['timer_threshold_exclusive']+8,e['first_aligned_timer'])
    def test_dispatch_and_shared_descendant_closure(self):
        self.require_source();d=REVIEW['review']['dispatch'];c=REVIEW['review']['child_closure']
        self.assertEqual(self.word(d['table_site']),d['handler']&0xffff)
        self.assertEqual([self.word(d['state_table']+i*2) for i in range(4)],d['state_targets'])
        self.assertEqual(self.word(c['descriptor']+6),c['split_list']&0xffff)
        self.assertEqual(self.word(c['split_list']),c['child_type'])
        self.assertEqual(self.word(c['split_list']+2)+1,c['child_count'])
        self.assertEqual(self.word(c['split_list']+4),c['slot_begin']);self.assertEqual(self.word(c['split_list']+6),c['slot_end'])
    def test_exact_source_constructors_and_exclusions(self):
        self.require_source();r=REVIEW['review']
        for s in r['expected_sites']+r['typed_exclusions']+[r['typed_bank_constructor'],r['already_translated_dbr']]:
            b=bytes.fromhex(s['expected_hex']);self.assertEqual(self.source[off(s['pc']):off(s['pc'])+len(b)],b)
        for pc,arg in zip(r['unchanged_queue_store_sites'],r['unchanged_queue_store_operands']):
            self.assertEqual(self.source[off(pc):off(pc)+3],bytes([0x99])+arg.to_bytes(2,'little'))
    def test_candidate_addresses_preserve_queue_offsets_and_rom_reads(self):
        self.require_source();r=REVIEW['review'];load=lambda f:json.loads((ROOT/'source'/f).read_text())
        expanded=load('coldboot-expanded-sites.json')
        for k in ('low_absolute','long_wram','indirect_jump','long_control'):expanded[k]=sorted(set(expanded[k])|set(REVIEW[k]))
        rom,_=build(self.source,load('stage6-resident-sites.json'),expanded,load('coldboot-low-long-sites.json'))
        for base in (0x100000,0x200000):
            for s in r['expected_sites']:
                b=bytes.fromhex(s['replacement_hex']);self.assertEqual(rom[base+off(s['pc']):base+off(s['pc'])+len(b)],b)
            for pc,arg in zip(r['unchanged_queue_store_sites'],r['unchanged_queue_store_operands']):
                self.assertEqual(rom[base+off(pc):base+off(pc)+3],bytes([0x99])+arg.to_bytes(2,'little'))
            for s in r['typed_exclusions']:
                b=bytes.fromhex(s['expected_hex']);self.assertEqual(rom[base+off(s['pc']):base+off(s['pc'])+len(b)],b)
            s=r['already_translated_dbr'];self.assertEqual(rom[base+off(s['pc']):base+off(s['pc'])+4],bytes.fromhex(s['replacement_hex']))
            s=r['typed_bank_constructor'];self.assertEqual(rom[base+off(s['pc']):base+off(s['pc'])+3],bytes.fromhex('a9 41 00'))
if __name__=='__main__':unittest.main()
