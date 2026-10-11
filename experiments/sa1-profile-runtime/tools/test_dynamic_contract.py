#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import unittest,json,copy
from pathlib import Path
from core import ContractError,Code
from dynamic_contract import validate_dynamic,resolve_dynamic,emit_guard
from publication_contract import validate_publication
R=Path(__file__).resolve().parents[1]
class DynamicTests(unittest.TestCase):
 def setUp(self):
  self.p=json.loads((R/'profiles/contra-spirits-jp-palette-tail.json').read_text());self.r=[0,0,0xa800,0x1dea,0,0,5,0];self.rom=bytearray(0x100000);self.word(0x2a801,0x8254);self.word(0x2a803,0x2200);self.word(0x40254,1)
 def word(self,a,v):self.rom[a:a+2]=v.to_bytes(2,'little')
 def resolve(self):return resolve_dynamic(self.p,self.rom,self.r)
 def bad(self):
  with self.assertRaises(ContractError):self.resolve()
 def test_min_count(self):self.assertEqual(self.resolve()['bytes'],2)
 def test_max_count(self):self.word(0x40254,511);self.assertEqual(self.resolve()['end'],0x2400)
 def test_count_even(self):self.word(0x40254,2);self.bad()
 def test_count_too_large(self):self.word(0x40254,513);self.bad()
 def test_upper_descriptor(self):self.r[2]=0xfffb;self.word(0x2fffc,0x8254);self.word(0x2fffe,0x2200);self.resolve()
 def test_descriptor_cross(self):self.r[2]=0xfffc;self.bad()
 def test_source_last_admitted(self):self.word(0x2a801,0xfffb);self.word(0x47ffb,1);self.resolve()
 def test_source_last_rejected(self):self.word(0x2a801,0xfffc);self.word(0x47ffc,1);self.bad()
 def test_exclusion_overlap(self):self.p['dynamic_transfer']['forbidden_wram_ranges'].append([0x2201,0x2203]);self.bad()
 def test_exclusion_touch_end(self):self.p['dynamic_transfer']['forbidden_wram_ranges'].append([0x2202,0x2210]);self.resolve()
 def test_exclusion_touch_start(self):self.p['dynamic_transfer']['forbidden_wram_ranges'].append([0x2100,0x2200]);self.resolve()
 def test_high_exclusion_encodes(self):self.p['dynamic_transfer']['forbidden_wram_ranges']=[[0x2300,0x10000]];c=Code();c.base=0x8200;emit_guard(c,self.p);c.label('guard_fail');c.finish()
 def test_full_abi_required(self):self.p['abi']['pass_registers']='p-only';self.bad()
 def test_e_admission(self):self.r[7]=1;self.bad()
 def test_d_admission(self):self.r[4]=1;self.bad()
 def test_dbr_admission(self):self.r[6]=6;self.bad()
 def test_m(self):self.r[5]=0x20;self.bad()
 def test_x(self):self.r[5]=0x10;self.bad()
 def test_decimal(self):self.r[5]=8;self.bad()
class PublicationTests(unittest.TestCase):
 def setUp(self):self.p=json.loads((R/'profiles/chou-makaimura-jp-oam-init-publication.json').read_text())
 def bad(self):
  with self.assertRaises(ContractError):validate_publication(self.p)
 def test_valid(self):validate_publication(self.p)
 def test_no_early_publish(self):self.p['publication']['publish_in_wrapper']=True;self.bad()
 def test_no_ack(self):self.p['publication']['ready_is_ack']=True;self.bad()
 def test_no_dma_borrow(self):self.p['transfers']['outputs'][0]['method']='dma';self.bad()
 def test_no_flag_copyback(self):self.p['transfers']['outputs'][0]['wram_offset']=0x379;self.bad()
 def test_no_irq_notification(self):self.p['publication']['completion']='irq';self.bad()
 def test_no_ambiguous_byte_clear(self):self.p['publication']['width']=1;self.bad()
if __name__=='__main__':unittest.main()
