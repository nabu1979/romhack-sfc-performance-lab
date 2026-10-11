# SPDX-License-Identifier: GPL-3.0-only
"""No commercial ROM: independent two-band semantic-template fixtures."""
import copy,hashlib,json,unittest
from pathlib import Path
from core import runtime,build_live,ContractError
from scatter_contract import shape,expected_transfers
R=Path(__file__).resolve().parents[1]
class ScatterContract(unittest.TestCase):
 def setUp(self):
  p=json.loads((R/'profiles/rs1-jp-rev1-opening-scatter.json').read_text());self.p=p;j=p['scatter_job_contract'];p['abi'].update(entry_d=0x300,exit_d=0x300);j.update(bands=2,dp=dict(position=0x70,count=0x40,step=0x43,value=0x46,inner=0x49,outer=0x4c),positions_source_pc=0x7e4000,positions_device_offset=0x60,scatter_source_base_pc=0x7e0800,scatter_device_first=0x280,count_table_pc=0x008800,step_table_pc=0x008806)
  self.rom=bytearray(0x100000);self.rom[0x7fd5:0x7fd9]=bytes([0x20,2,10,3]);self.rom[0x7fdb]=1;self.rom[0x800:0x80a]=b''.join(v.to_bytes(2,'little') for v in [2,3,2,1,2]);j['rom_windows']=[dict(file_offset=0x800,source_pc=0x008800,bytes=10,sha256=hashlib.sha256(self.rom[0x800:0x80a]).hexdigest())]
  p['kernel'].update(file_offset=0x1000,source_pc=0x009000,data_relocations=[dict(offset=1,width=1,expected=0x7e,replacement=0),dict(offset=15,width=2,expected=0x4000,replacement=0x60),dict(offset=82,width=3,expected=0x7e0800,replacement=0x278)]);code,_=shape(p);self.rom[0x1000:0x1000+len(code)]=code;p['kernel']['sha256']=hashlib.sha256(code).hexdigest();p['source']['sha256']=hashlib.sha256(self.rom).hexdigest();i,o=expected_transfers(self.rom,p);p['transfers']=dict(inputs=i,outputs=o)
 def run_job(self):return runtime(self.rom,self.p)
 def bad(self,change):change();self.assertRaises(ContractError,self.run_job)
 def test_positive_distinct_parameters(self):self.assertTrue(self.run_job()[2]['admission']['admitted'])
 def test_no_live(self):self.assertRaises(ContractError,build_live,self.rom,self.p)
 def test_unknown_kind(self):self.bad(lambda:self.p['scatter_job_contract'].update(kind='unknown'))
 def test_wrong_call_width(self):self.bad(lambda:self.p['kernel'].update(call_mx_by_offset={'57':[True,False]}))
 def test_wrong_helper_return_width(self):self.bad(lambda:self.p['kernel']['return_mx_by_offset'].update({'93':[True,False]}))
 def test_wrong_root_return_width(self):self.bad(lambda:self.p['kernel']['return_mx_by_offset'].update({'76':[False,False]}))
 def test_wrong_worker_d(self):self.bad(lambda:self.p['abi'].update(worker_d=0x300))
 def test_wrong_worker_result_d(self):self.bad(lambda:self.p['abi'].update(worker_exit_d=0x1234))
 def test_fabricated_source_d_result(self):self.bad(lambda:self.p['abi'].update(output_d_matches_entry=False,exit_d=0x1234))
 def test_decimal(self):self.bad(lambda:self.p['abi'].update(entry_decimal=True))
 def test_unknown_dbr(self):self.bad(lambda:self.p['abi'].update(entry_dbr=1))
 def test_no_window(self):self.bad(lambda:self.p['scatter_job_contract'].update(rom_windows=[]))
 def test_table_hash(self):self.bad(lambda:self.p['scatter_job_contract']['rom_windows'][0].update(sha256='0'*64))
 def test_table_mapping(self):self.bad(lambda:self.p['scatter_job_contract']['rom_windows'][0].update(source_pc=0x018800))
 def test_dp_overlap(self):self.bad(lambda:self.p['scatter_job_contract']['dp'].update(value=0x40))
 def test_position_overlap_dp(self):self.bad(lambda:self.p['scatter_job_contract'].update(positions_device_offset=0x40))
 def test_scatter_code_overlap(self):self.bad(lambda:self.p['scatter_job_contract'].update(scatter_device_first=0x3f0))
 def test_position_cross_bank(self):self.bad(lambda:self.p['scatter_job_contract'].update(positions_source_pc=0x7effff))
 def test_oversized_source_dp(self):self.bad(lambda:self.p['abi'].update(entry_d=0x1fff))
 def test_bands_zero(self):self.bad(lambda:self.p['scatter_job_contract'].update(bands=0))
 def test_extra_output_byte(self):self.bad(lambda:self.p['transfers']['outputs'][0].update(bytes=4))
 def test_pointer_restore_missing(self):self.bad(lambda:self.p['transfers']['outputs'][5].pop('value_translation'))
 def test_wrong_pointer_restore(self):self.bad(lambda:self.p['transfers']['outputs'][5]['value_translation'].update(source_value=0x7e4002))
 def test_copy_scatter_hole(self):self.bad(lambda:self.p['transfers']['outputs'][-1].update(bytes=4))
 def test_input_position_truncation(self):self.bad(lambda:self.p['transfers']['inputs'][0].update(bytes=2))
 def test_bwram_storage(self):self.bad(lambda:self.p['transfers']['inputs'][0].update(region='bwram'))
 def test_return_stack_overlap(self):self.bad(lambda:self.p['live_boot'].update(initial_scpu_stack=0x080f))
 def test_extra_relocation(self):self.bad(lambda:self.p['kernel']['data_relocations'].append(dict(offset=5,width=1,expected=0,replacement=1)))
 def test_wrong_scatter_relocation(self):self.bad(lambda:self.p['kernel']['data_relocations'][-1].update(replacement=0x280))
 def test_corrupt_rom_operand_even_rehashed(self):
  self.rom[0x1001]=0x7f;self.p['source']['sha256']=hashlib.sha256(self.rom).hexdigest();self.p['kernel']['sha256']=hashlib.sha256(self.rom[0x1000:0x105e]).hexdigest();self.assertRaises(ContractError,self.run_job)
if __name__=='__main__':unittest.main()
