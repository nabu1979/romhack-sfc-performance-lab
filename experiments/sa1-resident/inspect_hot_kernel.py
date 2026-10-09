#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bound one locally owned-ROM kernel; publish metadata, never its bytecode."""
import os,json,hashlib,collections
from pathlib import Path
R=Path(os.environ.get('SFC_RESIDENT_WORK',Path(__file__).resolve().parent));P=R/'private'
rom=(P/'gradius3-jp.sfc').read_bytes();sha=hashlib.sha256(rom).hexdigest();assert sha=='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
start,end=0xed71,0xedb4
# Only this inspected native M=0/X=0 instruction subset is accepted.
length={0xb5:2,0x10:2,0xb9:3,0x85:2,0x18:1,0xa5:2,0x65:2,0x38:1,0xe5:2,0x49:3,0x1a:1,0xc5:2,0xb0:2,0x6b:1,0x80:2,0xa9:3,0x90:2,0x30:2}
pc=start;boundaries=set();branches=[]
while pc<=end:
 boundaries.add(pc);opcode=rom[pc-0x8000];assert opcode in length
 if opcode in (0x10,0xb0,0x80,0x90,0x30):branches.append((pc,pc+2+int.from_bytes(rom[pc-0x8000+1:pc-0x8000+2],signed=True)))
 pc+=length[opcode]
assert pc==end+1 and all(target in boundaries for _,target in branches)
x=json.loads((P/'6f-wide-A1.json').read_text());t=x['candidate_timing_experiment'];l=t['candidate_access_observation']['private_live_contract'];steps=l['steps'];rows=[]
for rec in t['records'][:2]:
 selected=[s for s in steps if rec['arm_clock']<=s['clock']<rec['end_clock'] and s['regs']['pbr']==0 and start<=s['regs']['pc']<=end and s['opcode'] is not None]
 for s in selected:assert s['regs']['pc'] in boundaries and not s['regs']['e'] and s['regs']['p']&0x30==0 and s['regs']['d']==0 and s['regs']['dbr']==1
 rows.append({'wide_call_index':rec['call_index'],'observed_return_count':sum(s['regs']['pc']==end for s in selected),'instructions':len(selected),'original_cpu_master_cycles':sum(s['end_clock']-s['clock'] for s in selected)})
result={'schema_version':1,'rom_sha256':sha,'start':f'{start:06x}','end_inclusive':f'{end:06x}','source_bytes':end-start+1,'entries':['00ed71','00ed7e'],'native_16bit_instructions':len(boundaries),'relative_branches':[{'at':f'{a:06x}','target':f'{b:06x}'} for a,b in branches],'branches_stay_within_inspected_kernel':True,'complete_sampled_calls':rows,'relocation_status':'not implemented; indexed WRAM operands must be changed; register/flag and return ABI not validated on SA1','game_bytes_published':False}
(R/'evidence/hot-kernel.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
