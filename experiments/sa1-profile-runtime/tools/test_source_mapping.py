# SPDX-License-Identifier: GPL-3.0-only
import unittest,copy,json,hashlib
from pathlib import Path
from core import ContractError,runtime,build_live,finalize_header
from source_mapping import *
from build_fixture import build_fixture
from run_extracted_cases import battery_fixture
R=Path(__file__).resolve().parents[1]
class SourceContracts(unittest.TestCase):
 def setUp(self):
  self.p=json.loads((R/'profiles/ff6-jp-clear-char-prop.json').read_text());self.s=bytearray(0x300000);self.s[0xffd5]=0x31;self.s[0xffd6]=2;self.s[0xffd8]=3
  # Self-authored 8-bit load/store and clear fixture, not commercial bytes.
  self.code=bytes([0xa5,0,0x85,2,0x64,3,0x6b]);k=self.p['kernel'];k.update(bytes=len(self.code),expected_instruction_sites=4);self.s[k['file_offset']:k['file_offset']+len(self.code)]=self.code
  self.p['transfers']['outputs'][0].update(wram_offset=2,device_offset=2,bytes=2);self.identify()
 def identify(self):
  self.p['source']['sha256']=hashlib.sha256(self.s).hexdigest();k=self.p['kernel'];k['sha256']=hashlib.sha256(self.s[k['file_offset']:k['file_offset']+k['bytes']]).hexdigest()
 def bad(self,fn):
  fn();self.assertRaises(ContractError,runtime,self.s,self.p)
 def test_positive(self):self.assertTrue(runtime(self.s,self.p)[2]['admission']['admitted'])
 def test_worker_bwram(self):self.bad(lambda:self.p['abi'].update(worker_d=0x6000))
 def test_worker_mmio(self):self.bad(lambda:self.p['abi'].update(worker_d=0x2200))
 def test_wrong_output(self):self.bad(lambda:self.p['transfers']['outputs'][0].update(device_offset=4))
 def test_removed_input(self):self.bad(lambda:self.p['transfers'].update(inputs=[]))
 def test_save_transfer(self):self.bad(lambda:self.p['transfers']['inputs'][0].update(region='bwram'))
 def test_dma(self):self.bad(lambda:self.p['transfers']['inputs'][0].update(method='dma'))
 def test_live_policy(self):self.bad(lambda:self.p.update(source_image_policy='preserve-source'))
 def test_forged_live_hook(self):
  self.p.update(integration_status='live-hook-validated',live_hook={});self.assertRaises(ContractError,build_live,self.s,self.p)
 def test_wrong_mapper_pc(self):self.bad(lambda:self.p['kernel'].update(source_pc=0x29ca00))
 def test_wrong_header(self):self.bad(lambda:self.p['source'].update(header_offset=0x7fc0))
 def test_wrong_physical_size(self):self.bad(lambda:self.p['source'].update(bytes=0x400000))
 def test_wrong_revision(self):self.bad(lambda:self.p['source'].update(header_revision=1))
 def test_wrong_kernel_hash(self):self.bad(lambda:self.p['kernel'].update(sha256='0'*64))
 def test_operand_relocation(self):self.bad(lambda:self.p['kernel'].update(data_relocations=[{'offset':1,'width':1,'replacement':255}]))
 def test_source_save_extent(self):self.bad(lambda:self.p['source'].update(sram_bytes=0))
 def set_code(self,code,sites):
  k=self.p['kernel'];k.update(bytes=len(code),expected_instruction_sites=sites);self.s[k['file_offset']:k['file_offset']+len(code)]=bytes(code);self.p['transfers']={'inputs':[],'outputs':[]};self.identify()
 def test_stack_underflow(self):
  self.set_code([0x68,0x6b],2)
  with self.assertRaisesRegex(ContractError,'scratch stack underflow'):runtime(self.s,self.p)
 def test_stack_unbalanced(self):
  self.set_code([0x48,0x6b],2)
  with self.assertRaisesRegex(ContractError,'unbalanced scratch stack'):runtime(self.s,self.p)
 def test_stack_width_underflow(self):
  self.set_code([0x48,0xc2,0x20,0x68,0xe2,0x20,0x6b],5)
  with self.assertRaisesRegex(ContractError,'scratch stack underflow'):runtime(self.s,self.p)
 def test_stack_bound(self):
  self.set_code([0x48]*33+[0x68]*33+[0x6b],67)
  with self.assertRaisesRegex(ContractError,'scratch stack underflow or overflow'):runtime(self.s,self.p)
 def test_stack_mixed_width_balanced(self):
  self.set_code([0x48,0xc2,0x20,0xa9,0,0,0xe2,0x20,0x68,0x6b],6);self.assertTrue(runtime(self.s,self.p)[2]['admission']['admitted'])
 def test_conflicting_transfer_alias(self):
  self.p['transfers']['inputs'].append({'region':'iram','method':'cpu16','wram_offset':0x10,'device_offset':0,'bytes':2})
  with self.assertRaisesRegex(ContractError,'conflicting device transfer'):runtime(self.s,self.p)
 def test_undeclared_rom_data(self):self.bad(lambda:self.p['isolation'].update(rom_data_reads=True))
 def test_bank_crossing(self):self.bad(lambda:self.p['kernel'].update(file_offset=0x14fffd,source_pc=0xd4fffd))
 def test_no_original_call(self):self.assertRaises(ContractError,build_fixture,self.s,self.p,[0,0,0,0x1dfc,0,0x20,0,0],original_call=True)
 def test_canary_header(self):
  rom,_=build_fixture(self.s,self.p,[0,0,0,0x1dfc,0,0x20,0,0]);bml=(R/'source/sa1-1m-save-canary.bml').read_text();self.assertTrue(validate_canary_manifest(rom,bml)['nonvolatile']);finalize_header(rom,'WRONG ALLOCATION'.ljust(21));self.assertRaises(ContractError,validate_canary_manifest,rom,bml);battery_fixture(rom);self.assertTrue(validate_canary_manifest(rom,bml)['nonvolatile'])
  self.assertRaises(ContractError,validate_canary_manifest,rom,bml.replace('Save size=0x2000','Save size=0x20000'));self.assertRaises(ContractError,validate_canary_manifest,rom,bml.replace('Save size=0x2000','Save size=0x2000\n      volatile'))
 def test_save_aliases_rejected(self):
  for a in [0x400000,0x402000,0x410000,0x306000,0x700000]:self.assertRaises(ContractError,reject_save_overlap,a,2)
 def test_mirror_not_modulo(self):self.assertEqual(mirror(0x300000,0x300000),0x200000)
 def test_ff6_anchors(self):
  for a,o in [(0xd4ca00,0x14ca00),(0x00ff00,0xff00),(0xf00000,0x200000),(0xffffff,0x2fffff)]:self.assertEqual(decode_source(self.p['source'],a),('rom',o))
 def test_rs1_save_upper(self):
  s={'mapper':'lorom','bytes':0x100000}
  for a in [0x700000,0x708000,0xf08000]:self.assertEqual(decode_source(s,a),('save',0))
 def test_source_pc_roundtrip(self):
  for s in [self.p['source'],{'mapper':'lorom','bytes':0x100000}]:
   for off in [0,0x312,0x7fff,0x8000,s['bytes']-1]:self.assertEqual(decode_source(s,source_pc(s,off)),('rom',off))
if __name__=='__main__':unittest.main()
