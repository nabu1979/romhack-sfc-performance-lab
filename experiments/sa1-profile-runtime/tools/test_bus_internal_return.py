# SPDX-License-Identifier: GPL-3.0-only
import unittest,tempfile,json
from pathlib import Path
from check_bus_contract import compare
from core import ContractError
class InternalReturnTokens(unittest.TestCase):
 def test_equal_return_bytes_do_not_lose_byte_position(self):
  with tempfile.TemporaryDirectory() as td:
   p={'kernel':{'source_pc':0x7e7300,'bytes':128,'return_opcode':0x60},'layout':{'kernel_iram':0x400},'transfers':{'inputs':[],'outputs':[{'region':'iram','wram_offset':0x40,'device_offset':0x40,'bytes':1}]},'isolated_job_contract':{'internal_jsr_rts':True},'_audit_control':[{'opcode':0x20,'offset':0x71}]}
   stems=[]
   for name,origin in [('cpu',0x7e7300),('sa',0x400)]:
    stem=Path(td)/name;stems.append(stem);Path(str(stem)+'.json').write_text(json.dumps({'entry':[0,0,0,0x1ef,0,0,0,0]}));ret=(origin+0x73)&65535;hi,lo=ret>>8,ret&255
    events=[(origin,0x40,1,1),(origin+0x71,0x1ef,hi,1),(origin+0x71,0x1ee,lo,1),(origin+0x7f,0x1ee,lo,0),(origin+0x7f,0x1ef,hi,0)]
    Path(str(stem)+'.bus.tsv').write_text(''.join(' '.join(map(str,e))+'\n' for e in events))
   job={'descriptor_bus_ranges':[],'source_bus_range':[0,0]};self.assertTrue(compare(p,job,*stems)['passed'])
   f=Path(str(stems[1])+'.bus.tsv');s=f.read_text().splitlines();r=s[-1].split();r[2]=str(int(r[2])^1);s[-1]=' '.join(r);f.write_text('\n'.join(s)+'\n');self.assertRaises(ContractError,compare,p,job,*stems)
if __name__=='__main__':unittest.main()
