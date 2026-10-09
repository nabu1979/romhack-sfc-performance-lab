#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os,json,hashlib,collections
from pathlib import Path
R=Path(os.environ.get('SFC_KERNEL_WORK',Path(__file__).resolve().parent));L=Path(os.environ.get('SFC_RESIDENT_WORK',R.parent/'sfc-live-contract-20261009'));doc=json.loads((L/'private/wide-A1.json').read_text());t=doc['candidate_timing_experiment'];live=t['candidate_access_observation']['private_live_contract'];steps=live['steps'];events=collections.defaultdict(list)
for e in live['events']:events[e['step']].append(e)
def canon(ad):
 b=ad>>16;o=ad&65535
 if b in (126,127):return ad-0x7e0000
 if (b&127)<64 and o<8192:return o
 raise AssertionError(('non-WRAM kernel data',hex(ad)))
cases=[];i=0
while i<len(steps):
 s=steps[i];pc=s['regs']['pc']
 if s['owner']!=1 or s['opcode'] is None or pc not in (0xed71,0xed7e):i+=1;continue
 assert i>0 and steps[i-1]['opcode']==0x22
 begin=i;inputs={};writes={};seen=set();path=[];clocks=0;foreign_before=None;foreign_writes=set();foreign_cycles=0
 while True:
  z=steps[i]
  if z['owner']==1 and z['opcode'] is not None:
   if foreign_before is not None:assert foreign_before==z['regs'];foreign_before=None
   assert z['regs']['pbr']==0 and 0xed71<=z['regs']['pc']<=0xedb4
   path.append(z['regs']['pc']);clocks+=z['end_clock']-z['clock']
   for e in events[i]:
    if e['kind']!=0:continue
    ad=canon(e['addr'])
    if e['write']:writes[ad]=e['value'];seen.add(ad)
    elif ad not in seen:
     if ad in inputs:assert inputs[ad]==e['value']
     inputs[ad]=e['value']
   if z['regs']['pc']==0xedb4:
    assert z['opcode']==0x6b;break
  else:
   assert z['owner']==2
   if foreign_before is None:foreign_before=z['regs']
   foreign_cycles+=z['end_clock']-z['clock']
   for e in events[i]:
    if e['kind']==0 and e['write']:foreign_writes.add(canon(e['addr']))
  i+=1
 assert not foreign_writes.intersection(set(inputs)|set(writes)) and foreign_before is None
 result=steps[i+1]['regs'];entry=steps[begin]['regs'];assert result['s']==entry['s']+3
 assert not entry['e'] and entry['d']==0 and entry['dbr']==1 and entry['p']&0x30==0
 cases.append({'index':len(cases),'entry':entry,'expected':result,'input_bytes':sorted(inputs.items()),'expected_writes':sorted(writes.items()),'original_path':path,'original_kernel_cpu_mc':clocks,'excluded_interrupt_mc':foreign_cycles})
 i+=1
assert len(cases)==210
(R/'private/kernel-cases.json').write_text(json.dumps(cases,separators=(',',':'))+'\n');groups=collections.defaultdict(list)
for c in cases:groups[tuple(c['original_path'])].append(c['index'])
summary={'schema_version':1,'private_trace_sha256':hashlib.sha256((L/'private/wide-A1.json').read_bytes()).hexdigest(),'cases':len(cases),'calls_with_excluded_register_preserving_interrupt':sum(c['excluded_interrupt_mc']!=0 for c in cases),'excluded_interrupt_mc':sum(c['excluded_interrupt_mc'] for c in cases),'original_cpu_mc_sum':sum(c['original_kernel_cpu_mc'] for c in cases),'path_groups':[{'representative':g[0],'count':len(g),'steps':len(p)} for p,g in groups.items()],'input_semantics':'per-call WRAM bytes read before local write, real values private; native register entry contract; original return stack excluded','rom_bytes_published':False}
(R/'evidence/case-manifest.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
