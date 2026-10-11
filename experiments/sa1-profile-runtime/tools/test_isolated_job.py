# SPDX-License-Identifier: GPL-3.0-only
import unittest,json,hashlib,copy
from pathlib import Path
from core import runtime,ContractError,build_live
R=Path(__file__).resolve().parents[1]
class CapturedJob(unittest.TestCase):
 def setUp(self):
  self.p=json.loads((R/'profiles/ff6-jp-title-palette-captured.json').read_text());p=self.p;self.rom=bytearray(0x300000);self.rom[0xffd5:0xffd9]=bytes([0x31,2,12,3]);p['source']['sha256']=hashlib.sha256(self.rom).hexdigest()
  # Independently authored two-word OR fixture with different pointers/scratch.
  code=bytes([0xa2,2,0,0xa4,2,0xb1,0x50,0x85,0x40,0xb1,0x60,0x85,0x42,0x20,0x1a,0x23,0xa5,0x40,0x91,0x50,0xc8,0xc8,0xca,0xd0,0xec,0x60,0xa5,0x40,0x05,0x42,0x85,0x40,0x60]);self.ram=bytearray(0x20000);self.ram[0x2300:0x2300+len(code)]=code;p['kernel'].update(file_offset=0x2300,source_pc=0x7e2300,bytes=len(code),expected_instruction_sites=18,sha256=hashlib.sha256(code).hexdigest())
  def t(w,d,n):return dict(region='iram',method='cpu16',wram_offset=w,device_offset=d,bytes=n)
  p['transfers']={'inputs':[t(2,2,2),t(0x70,0x70,2),t(0x50,0x50,2),t(0x60,0x60,2),t(0x1000,0x280,4),t(0x1100,0x290,4)],'outputs':[t(0x1000,0x280,4),t(0x40,0x40,4)]}
  j=p['isolated_job_contract'];j.update(window_bytes=4,zero_index_offset=2,comparison_word=0x70,publication_gate=0x10,guards=[dict(kind='word-equals',offset=2,value=0),dict(kind='word-equals',offset=0x50,value=0x1000),dict(kind='word-equals',offset=0x60,value=0x1100),dict(kind='word-range',offset=0x70,minimum=0,maximum=31),dict(kind='byte-equals',offset=0x10,value=0)],worker_input_fixups=[dict(device_offset=0x50,source_wram_offset=0x50,source_value=0x1000,worker_value=0x280,bytes=2),dict(device_offset=0x60,source_wram_offset=0x60,source_value=0x1100,worker_value=0x290,bytes=2)])
 def run_job(self):return runtime(self.rom,self.p,self.ram)
 def bad(self,change):change();self.assertRaises(ContractError,self.run_job)
 def test_positive(self):self.assertTrue(self.run_job()[2]['admission']['admitted'])
 def test_payload_required(self):self.assertRaises(ContractError,runtime,self.rom,self.p)
 def test_payload_hash(self):self.ram[0x2301]^=1;self.assertRaises(ContractError,self.run_job)
 def test_no_contract(self):self.p.pop('isolated_job_contract');self.p['kernel']['return_opcode']=0x6b;self.assertRaises(ContractError,self.run_job)
 def test_no_fixups(self):self.bad(lambda:self.p['isolated_job_contract'].update(worker_input_fixups=[]))
 def test_one_fixup(self):self.bad(lambda:self.p['isolated_job_contract']['worker_input_fixups'].pop())
 def test_duplicate_fixup(self):self.p['isolated_job_contract']['worker_input_fixups'][1]=self.p['isolated_job_contract']['worker_input_fixups'][0].copy();self.assertRaises(ContractError,self.run_job)
 def test_missing_zero_guard(self):self.bad(lambda:self.p['isolated_job_contract']['guards'].pop(0))
 def test_missing_pointer_guard(self):self.bad(lambda:self.p['isolated_job_contract']['guards'].pop(1))
 def test_missing_counter_guard(self):self.bad(lambda:self.p['isolated_job_contract']['guards'].pop(3))
 def test_missing_publication_guard(self):self.bad(lambda:self.p['isolated_job_contract']['guards'].pop(4))
 def test_wrong_scalar_transfer(self):self.bad(lambda:self.p['transfers']['inputs'][0].update(device_offset=6))
 def test_output_alias(self):self.bad(lambda:self.p['transfers']['outputs'][0].update(wram_offset=0x1100))
 def test_missing_output(self):self.bad(lambda:self.p['transfers']['outputs'].pop(0))
 def test_extra_output(self):self.p['transfers']['outputs'].append(dict(region='iram',method='cpu16',wram_offset=0xa0,device_offset=0xa0,bytes=2));self.assertRaises(ContractError,self.run_job)
 def test_nonprivate_window(self):self.bad(lambda:self.p['isolated_job_contract']['worker_input_fixups'][0].update(worker_value=0x200))
 def test_bad_dbr(self):self.bad(lambda:self.p['abi'].update(worker_dbr=0x7e))
 def test_no_dbr_adapter(self):self.bad(lambda:self.p['abi'].update(scpu_mailbox_dbr_adapter=False))
 def test_m8_root(self):self.bad(lambda:self.p['kernel'].update(entry_mx=[True,False]))
 def test_live_rejected(self):self.assertRaises(ContractError,build_live,self.rom,self.p)
 def mutate_code(self,offset,value):
  self.ram[0x2300+offset]=value;k=self.p['kernel'];k['sha256']=hashlib.sha256(self.ram[0x2300:0x2300+k['bytes']]).hexdigest()
 def test_loop_count_guard(self):self.mutate_code(1,3);self.assertRaises(ContractError,self.run_job)
 def test_index_source_guard(self):self.mutate_code(4,4);self.assertRaises(ContractError,self.run_job)
 def test_root_pointer_shape(self):self.mutate_code(6,0x60);self.assertRaises(ContractError,self.run_job)
 def test_root_scratch_bounds(self):self.mutate_code(12,0x80);self.assertRaises(ContractError,self.run_job)
 def test_helper_index_mutation(self):self.mutate_code(26,0xa4);self.assertRaises(ContractError,self.run_job)
 def test_pointer_materialization(self):self.mutate_code(27,0x50);self.assertRaises(ContractError,self.run_job)
 def test_scratch_identity(self):self.p['transfers']['outputs'][1]['wram_offset']=0x80;self.assertRaises(ContractError,self.run_job)
 def test_pointer_identity(self):
  self.p['isolated_job_contract']['worker_input_fixups'][0]['source_wram_offset']=0x54;self.p['isolated_job_contract']['guards'][1]['offset']=0x54;self.p['transfers']['inputs'][2]['wram_offset']=0x54;self.assertRaises(ContractError,self.run_job)
 def test_wrong_source_bank(self):self.p['abi']['entry_dbr']=0x7f;self.assertRaises(ContractError,self.run_job)
 def test_publication_gate_output(self):
  self.p['isolated_job_contract']['publication_gate']=0x40;self.p['isolated_job_contract']['guards'][-1]['offset']=0x40;self.assertRaises(ContractError,self.run_job)
 def test_output_return_stack(self):
  self.p['live_boot']['initial_scpu_stack']=0x1003;self.assertRaises(ContractError,self.run_job)
 def test_read_before_write_output(self):
  k=self.p['kernel'];code=bytes([0xa5,0x44,0x85,0x44,0xa5,0x40,0x05,0x42,0x85,0x40,0x60]);self.ram[0x231a:0x231a+len(code)]=code;k['bytes']=26+len(code);k['expected_instruction_sites']+=2;k['sha256']=hashlib.sha256(self.ram[0x2300:0x2300+k['bytes']]).hexdigest();self.p['transfers']['outputs'][1]['bytes']=6;self.assertRaises(ContractError,self.run_job)
 def test_conditionally_uninitialized_output(self):
  k=self.p['kernel'];code=bytes([0xa5,0x40,0xf0,2,0x85,0x44,0x05,0x42,0x85,0x40,0x60]);self.ram[0x231a:0x231a+len(code)]=code;k['bytes']=26+len(code);k['expected_instruction_sites']+=2;k['sha256']=hashlib.sha256(self.ram[0x2300:0x2300+k['bytes']]).hexdigest();self.p['transfers']['outputs'][1]['bytes']=6;self.assertRaises(ContractError,self.run_job)
 def test_fabricated_d_result(self):self.p['abi'].update(output_d_matches_entry=False,exit_d=0x1234);self.assertRaises(ContractError,self.run_job)
if __name__=='__main__':unittest.main()
