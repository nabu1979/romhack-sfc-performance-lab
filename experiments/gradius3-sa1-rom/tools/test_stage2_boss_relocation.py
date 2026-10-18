#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Typed, bounded stage2 boss-family relocation review; no emulator needed."""
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
REVIEW=json.loads((ROOT/'source/stage2-boss-reviewed-sites.json').read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
class Stage2BossTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=os.getenv('SFC_OWNER_SOURCE') or os.getenv('SFC_SOURCE_ROM');cls.source=Path(p).read_bytes() if p else None
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private ROM')
        self.assertEqual(hashlib.sha256(self.source).hexdigest(),REVIEW['review']['source_sha256'])
    def word(self,pc):return int.from_bytes(self.source[off(pc):off(pc)+2],'little')
    def test_exact_scope_and_counts(self):
        self.assertEqual([len(REVIEW[k]) for k in ['low_absolute','long_wram','indirect_jump','long_control']],[25,6,2,51])
        self.assertEqual(REVIEW['indirect_jump'],[0x29a76,0x29ca0])
        self.assertEqual(REVIEW['long_wram'],[0x29c08,0x29c11,0x29c18,0x29c1e,0x29c27,0x29c2e])
        sites=REVIEW['review']['expected_sites'];self.assertEqual(len({s['pc'] for s in sites}),84)
        self.assertTrue(all(0x299e3<=s['pc']<0x29e20 for s in sites))
    def test_source_ranges_and_exact_bytes(self):
        self.require_source();r=REVIEW['review']
        for s in r['expected_sites']+r['typed_exclusions']:
            b=bytes.fromhex(s['expected_hex']);self.assertEqual(self.source[off(s['pc']):off(s['pc'])+len(b)],b)
        for s in r['instruction_ranges']:
            self.assertEqual(self.source[off(s['begin']):off(s['end_exclusive'])],bytes.fromhex(s['expected_hex']))
    def test_dispatch_state_tables_and_spawn_closure(self):
        self.require_source();r=REVIEW['review']
        for d in r['dispatch']:self.assertEqual(self.word(0x1b864+2*d['type']),d['handler']&65535)
        for d in r['state_tables']:self.assertEqual([self.word(d['pc']+i*2) for i in range(len(d['targets']))],d['targets'])
        self.assertEqual([s['parent'] for s in r['spawn_closure']],[0x54,0x88,0x89,0x8a])
        for s in r['spawn_closure']:
            for pc in s['sites']:
                b=self.source[off(pc):off(pc)+4];self.assertIn(b,[bytes.fromhex('22 b1 81 02'),bytes.fromhex('22 91 81 02')])
        # Constructor operands prove child types without inferring from adjacent data.
        for pc,t in [(0x29a8d,0x89),(0x29a97,0x88),(0x29aa1,0x8c),(0x29cae,0x20),(0x29cbe,0x20),(0x29c79,0x8a),(0x29d30,0x8a),(0x29d94,0x8b),(0x29da2,0x8b),(0x29db7,0x8b)]:
            self.assertEqual(self.source[off(pc):off(pc)+3],bytes([0xa9,t,0]))
    def test_projectile_effect_and_finite_boss_death_script(self):
        self.require_source();r=REVIEW['review'];d=r['death_effect_closure']
        for e in d['entries']:
            self.assertEqual(e['pc'],d['conversion_table_base']+2*e['type'])
            self.assertEqual(self.word(e['pc'])&255,e['effect'])
        for t,h in [(0x56,0x8567),(0x57,0x8562)]:self.assertEqual(self.word(0x1b864+2*t),h)
        d=r['boss_death_script']
        self.assertEqual([self.word(d['script']+2*i) for i in range(7)],d['script_words'])
        for pc in d['spawn_record_pointers']:self.assertEqual(self.word(pc),0x42)
        self.assertEqual(self.source[off(d['pointer_constructor']):off(d['pointer_constructor'])+3],bytes.fromhex('a9 c4 fd'))
    def test_typed_transformations_and_bank07_exclusion(self):
        for s in REVIEW['review']['expected_sites']:
            b=bytes.fromhex(s['expected_hex']);new=bytes.fromhex(s['sa1_replacement_hex']);arg=int.from_bytes(b[1:],'little')
            kind=s['kind'];self.assertIn(s['pc'],REVIEW[kind]);self.assertEqual(new[0],b[0])
            delta={'low_absolute':0x6000,'indirect_jump':0x6000,'long_wram':-0x3e0000,'long_control':0x200000}[kind]
            self.assertEqual(int.from_bytes(new[1:],'little'),arg+delta)
            if kind=='long_control':self.assertIn(b[0],[0x22,0x5c])
            if kind=='long_wram':self.assertEqual(arg>>16,0x7e)
        excluded={s['pc']:s for s in REVIEW['review']['typed_exclusions']}
        for pc in [0x29bd8,0x29bdd,0x29be5,0x29be9,0x29bf8,0x29c03,0x29bc8,0x29c24]:self.assertIn(pc,excluded)
        self.assertEqual(excluded[0x29c24]['expected_hex'],'a9 07 00')
    def test_existing_dependencies_and_both_resident_copies(self):
        self.require_source();r=REVIEW['review'];load=lambda f:json.loads((ROOT/'source'/f).read_text())
        inv=load('stage6-resident-sites.json');expanded=load('coldboot-expanded-sites.json')
        for dep in r['already_reviewed_dependencies']:self.assertIn(dep['pc'],set(inv[dep['kind']])|set(expanded[dep['kind']]))
        for k in ['low_absolute','long_wram','indirect_jump','long_control']:expanded[k]=sorted(set(expanded[k])|set(REVIEW[k]))
        rom,_=build(self.source,inv,expanded,load('coldboot-low-long-sites.json'))
        for base,key in [(0x100000,'scpu_replacement_hex'),(0x200000,'sa1_replacement_hex')]:
            for s in r['expected_sites']:
                b=bytes.fromhex(s[key]);o=base+off(s['pc']);self.assertEqual(rom[o:o+len(b)],b,f'{base:x}:{s["pc"]:x}')
            for s in r['typed_exclusions']:
                b=bytes.fromhex(s['expected_hex']);o=base+off(s['pc']);self.assertEqual(rom[o:o+len(b)],b)
if __name__=='__main__':unittest.main()
