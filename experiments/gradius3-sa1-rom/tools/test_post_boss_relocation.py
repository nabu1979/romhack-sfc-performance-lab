#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Post-boss review tests; union proposed sites in memory, never edit inventories."""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'source'/n).read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
REVIEW=load('post-boss-reviewed-sites.json')

def verify(rom):
    for site in REVIEW['review']['expected_sites']:
        old=bytes.fromhex(site['expected_hex']);new=bytes.fromhex(site['replacement_hex'])
        for base in (0x100000,0x200000):
            expected=old if base==0x100000 and site['kind']=='long_control' else new
            at=base+off(site['pc'])
            if rom[at:at+len(expected)]!=expected:raise AssertionError(f"Mismatch{site['pc']:06X},base{base:06X}")

class PostBossRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.getenv('SFC_OWNER_SOURCE');cls.source=Path(path).read_bytes() if path else None
        cls.inv=load('stage6-resident-sites.json');cls.exp=load('coldboot-expanded-sites.json');cls.low=load('coldboot-low-long-sites.json')
        for kind in ('low_absolute','long_wram','indirect_jump','long_control'):
            cls.exp[kind]=sorted(set(cls.exp[kind])|set(REVIEW[kind]))
        if cls.source is not None:cls.rom,_=build(cls.source,cls.inv,cls.exp,cls.low)
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private source')
    def test_source_and_typed_operands(self):
        self.require_source();self.assertEqual(hashlib.sha256(self.source).hexdigest(),REVIEW['review']['source_sha256'])
        self.assertEqual(len(REVIEW['review']['expected_sites']),6)
        for site in REVIEW['review']['expected_sites']:
            b=bytes.fromhex(site['expected_hex']);at=off(site['pc']);self.assertEqual(self.source[at:at+len(b)],b)
            self.assertEqual(b[0],site['opcode']);self.assertEqual(int.from_bytes(b[1:],'little'),site['operand'])
            delta=0x6000 if site['kind']=='low_absolute' else 0x200000
            self.assertEqual(bytes.fromhex(site['replacement_hex']),b[:1]+(site['operand']+delta).to_bytes(len(b)-1,'little'))
    def test_six_replacements(self):
        self.require_source();verify(self.rom)
    def test_missing_connected_tail_detected(self):
        self.require_source();a=copy.deepcopy(self.inv);b=copy.deepcopy(self.exp)
        for inv in (a,b):inv['long_control']=[pc for pc in inv['long_control'] if pc!=0x8d6e]
        broken,_=build(self.source,a,b,self.low)
        with self.assertRaisesRegex(AssertionError,'008D6E'):verify(broken)
    def test_rom_reads_and_bank_constructors_unchanged(self):
        self.require_source()
        patterns={0x028450:'a9 06 48 ab',0x02846e:'a9 01 48 ab',0x028497:'a9 01 48 ab',0x0284a5:'a9 01 48 ab',0x028456:'b9 00 00',0x02845e:'b9 02 00',0x028463:'b9 04 00',0x028468:'b9 00 00',0x028435:'a9 c0 08',0x02843a:'a9 00 12',0x8d6b:'a9 7e 00'}
        for pc,value in patterns.items():
            b=bytes.fromhex(value);at=off(pc);self.assertEqual(self.source[at:at+len(b)],b)
            for base in (0x100000,0x200000):self.assertEqual(self.rom[base+at:base+at+len(b)],b,hex(pc))

if __name__=='__main__':unittest.main()
