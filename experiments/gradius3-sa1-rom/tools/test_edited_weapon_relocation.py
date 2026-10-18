#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Independent static checks for the edited option/shield relocation repair."""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
def load(name):return json.loads((ROOT/'source'/name).read_text())
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
REVIEW=load('edited-weapon-reviewed-sites.json')

def verify(rom):
    for site in REVIEW['review']['expected_sites']:
        old=bytes.fromhex(site['expected_hex']);new=bytes.fromhex(site['replacement_hex'])
        for base in (0x100000,0x200000):
            wanted=old if site['kind']=='long_control' and base==0x100000 else new
            at=base+off(site['pc'])
            if rom[at:at+len(wanted)]!=wanted:
                raise AssertionError(f"Edited weapon relocation mismatch {site['pc']:06X} base{base:06X}")

class EditedWeaponRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.getenv('SFC_OWNER_SOURCE');cls.source=Path(path).read_bytes() if path else None
        cls.inv=load('stage6-resident-sites.json');cls.exp=load('coldboot-expanded-sites.json');cls.low=load('coldboot-low-long-sites.json')
        if cls.source is not None:cls.rom,_=build(cls.source,cls.inv,cls.exp,cls.low)
    def require_source(self):
        if self.source is None:self.skipTest('Set SFC_OWNER_SOURCE to matching private source')
    def test_review_typed_and_inventory_covered(self):
        sites=REVIEW['review']['expected_sites'];self.assertEqual(len(sites),15)
        self.assertEqual(len({s['pc'] for s in sites}),15)
        for kind in ('low_absolute','long_wram','indirect_jump','long_control'):
            self.assertEqual(REVIEW[kind],sorted(s['pc'] for s in sites if s['kind']==kind))
            self.assertTrue(set(REVIEW[kind])<=set(self.inv[kind])|set(self.exp.get(kind,[])))
        for s in sites:
            old=bytes.fromhex(s['expected_hex']);self.assertEqual(old[0],s['opcode'])
            value=int.from_bytes(old[1:],'little');self.assertEqual(value,s['operand'])
            delta=0x200000 if s['kind']=='long_control' else 0x6000
            self.assertEqual(bytes.fromhex(s['replacement_hex']),old[:1]+(value+delta).to_bytes(len(old)-1,'little'))
    def test_source_exact_bytes(self):
        self.require_source();self.assertEqual(hashlib.sha256(self.source).hexdigest(),REVIEW['review']['source_sha256'])
        for s in REVIEW['review']['expected_sites']:
            b=bytes.fromhex(s['expected_hex']);self.assertEqual(self.source[off(s['pc']):off(s['pc'])+len(b)],b)
    def test_all_replacements_and_scpu_calls(self):
        self.require_source();verify(self.rom)
    def test_removed_call_detected(self):
        self.require_source();a=copy.deepcopy(self.inv);b=copy.deepcopy(self.exp)
        for inventory in (a,b):inventory['long_control']=[pc for pc in inventory['long_control'] if pc!=0xdc27]
        broken,_=build(self.source,a,b,self.low)
        with self.assertRaisesRegex(AssertionError,'00DC27'):verify(broken)
    def test_rom_tables_preserved(self):
        self.require_source()
        # Dispatch tables and ROM motion/descriptor data, including operands
        # numerically resembling code addresses implicated by the audit.
        for start,end in ((0xdba0,0xdba8),(0xe2c7,0xe2cd),(0x01dbca,0x01dc12),(0x01a928,0x01a950),(0x01aa1c,0x01aa2c)):
            for base in (0x100000,0x200000):
                self.assertEqual(self.rom[base+off(start):base+off(end)],self.source[off(start):off(end)],hex(start))
        for pc in (0x02839b,0x0283a9,0x02814f,0xe64b,0xe659,0xe65e,0xe4c4):
            for base in (0x100000,0x200000):
                self.assertEqual(self.rom[base+off(pc):base+off(pc)+3],self.source[off(pc):off(pc)+3],hex(pc))
    def test_unmodified_handler_bytes_preserved(self):
        self.require_source()
        allsites={k:set(self.inv[k])|set(self.exp.get(k,[])) for k in ('low_absolute','long_wram','indirect_jump','long_control')}
        for base in (0x100000,0x200000):
            changed=set()
            for kind,pcs in allsites.items():
                if kind=='long_control' and base==0x100000:continue
                width=3 if kind in ('long_control','long_wram') else 2
                for pc in pcs:changed.update(off(pc)+i for i in range(1,width+1))
            for start,end in ((0xdc04,0xdc81),(0xe41e,0xe4da)):
                for p in range(off(start),off(end)):
                    if p not in changed:self.assertEqual(self.rom[base+p],self.source[p],f'base{base:X},offset{p:X}')

if __name__=='__main__':unittest.main()
