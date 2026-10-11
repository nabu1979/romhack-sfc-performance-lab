#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import unittest,copy,hashlib,json
from pathlib import Path
from core import *
R=Path(__file__).resolve().parents[1]
class AdmissionTests(unittest.TestCase):
 def setUp(self):
  self.p=json.loads((R/'profiles/gradius3-jp-oam-v01.json').read_text());self.s=bytearray(0x80000);self.s[:4]=bytes.fromhex('18fb78d8');self.s[0x7fd5]=0x20;self.s[0x7fd7]=9;self.s[0x2a2:0x2a6]=bytes.fromhex('22f18e00');self.s[0xef1]=0x6b
  self.p['source']['sha256']=hashlib.sha256(self.s).hexdigest();self.p['kernel'].update(bytes=1,expected_instruction_sites=1,data_relocations=[])
 def refused(self,fn=admit):
  with self.assertRaises(ContractError):fn(self.s,self.p)
 def test_valid_self_authored_fixture(self):self.assertTrue(admit(self.s,self.p)['admitted']);self.assertEqual(audit_kernel(self.s,self.p)['covered_bytes'],1)
 def test_wrong_source_hash(self):self.s[40]^=1;self.refused()
 def test_wrong_length(self):self.s.append(0);self.refused()
 def test_hirom_unsupported(self):self.p['source']['mapper']='hirom';self.refused()
 def test_hardware_chip_unsupported(self):self.s[0x7fd6]=3;self.p['source']['sha256']=hashlib.sha256(self.s).hexdigest();self.p['source']['cartridge_type']=3;self.refused()
 def test_revision_mismatch(self):self.p['source']['header_revision']=1;self.refused()
 def test_emulation_mode(self):self.p['abi']['entry_e']=True;self.refused()
 def test_original_rom_overwrite(self):self.p['layout']['boot_file_offset']=0x40000;self.refused()
 def test_iram_stack_overlap(self):self.p['transfers']['outputs']=[{'region':'iram','wram_offset':0,'device_offset':0x180,'bytes':2,'method':'cpu16'}];self.refused()
 def test_iram_mailbox_overlap(self):self.p['transfers']['outputs']=[{'region':'iram','wram_offset':0,'device_offset':0x200,'bytes':2,'method':'cpu16'}];self.refused()
 def test_iram_code_overlap(self):self.p['transfers']['outputs']=[{'region':'iram','wram_offset':0,'device_offset':0x3ff,'bytes':2,'method':'cpu16'}];self.refused()
 def test_odd_address_even_word_valid(self):self.p['transfers']['outputs']=[{'region':'iram','wram_offset':0x379,'device_offset':0x379,'bytes':2,'method':'cpu16'}];self.assertTrue(admit(self.s,self.p)['admitted'])
 def test_odd_length_refused(self):self.p['transfers']['outputs'][0]['bytes']=3;self.refused()
 def test_d_change_without_contract(self):self.p['abi']['output_d_matches_entry']=False;self.refused()
 def test_d_change_explicit_contract(self):self.p['abi'].update(output_d_matches_entry=False,exit_d=0);self.assertTrue(admit(self.s,self.p)['admitted'])
 def test_hdma_ownership_missing(self):self.p['transfers']['requires_hdma_disabled']=False;self.refused()
 def test_unreviewed_context(self):self.s[0xef1]=0x2b;self.refused(audit_kernel)
 def test_indirect_control(self):self.s[0xef1]=0x6c;self.refused(audit_kernel)
 def test_return_width_mismatch(self):self.p['abi']['exit_mx']=[True,True];self.refused(audit_kernel)
 def test_relocation_expected_mismatch(self):self.p['kernel']['data_relocations']=[{'offset':0,'width':1,'expected':0,'replacement':1}];self.refused(relocate)
 def test_external_control(self):self.s[0xef1:0xef5]=bytes.fromhex('222381006b');self.p['kernel']['bytes']=5;self.refused(audit_kernel)
 def test_partial_byte_coverage(self):self.p['kernel']['bytes']=2;self.refused(audit_kernel)
 def test_unsafe_caller_dbr(self):self.p['abi']['entry_dbr']=0x7e;self.refused()
 def test_unsafe_worker_dbr(self):self.p['abi']['worker_dbr']=0x40;self.refused()
 def test_bank_crossing_image(self):self.p['layout']['image_file_offset']=0x87e00;self.refused()
 def test_relocation_cannot_change_opcode(self):self.p['kernel']['data_relocations']=[{'offset':0,'width':1,'expected':107,'replacement':219}];self.refused(relocate)
 def test_new_profile_cannot_build_live(self):self.p['integration_status']='isolated-kernel-only';self.refused(build_live)
 def test_position_dependent_phk_refused(self):self.s[0xef1]=0x4b;self.refused(audit_kernel)
 def test_position_dependent_per_refused(self):self.s[0xef1]=0x62;self.refused(audit_kernel)
 def test_rts_root_not_implemented(self):self.p['kernel']['return_opcode']=0x60;self.refused()
 def test_stack_context_tsc_refused(self):self.s[0xef1]=0x3b;self.refused(audit_kernel)
 def test_stack_context_tsx_refused(self):self.s[0xef1]=0xba;self.refused(audit_kernel)
 def test_rts_any_path_refused(self):self.s[0xef1:0xef6]=bytes.fromhex('d001606bea');self.p['kernel']['bytes']=4;self.refused(audit_kernel)
 def test_jsr_not_in_prototype(self):self.s[0xef1]=0x20;self.refused(audit_kernel)
 def test_stack_relative_not_in_prototype(self):self.s[0xef1]=0xa3;self.refused(audit_kernel)
 def test_source_bank_crossing(self):self.p['kernel'].update(file_offset=0x7fff,source_pc=0xffff,bytes=2);self.refused()
 def test_restricted_build(self):a,info=build_live(self.s,self.p);self.assertEqual(len(a),0x100000);self.assertEqual(a[0x7fd5],0x23)
if __name__=='__main__':unittest.main()
