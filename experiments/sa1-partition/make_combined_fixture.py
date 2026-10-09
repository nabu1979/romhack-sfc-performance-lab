#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Measured dynamic-register handshake and sparse RAM copies, private game compute."""
import json,struct
from pathlib import Path
from make_partition_fixture import generate,Code,R

def spans(values):
 out=[]
 for a in sorted(set(values)):
  if out and a==out[-1][1]+1:out[-1][1]=a
  else:out.append([a,a])
 return out

def copy(c,direction,n,addr):
 if n>=56:
  for a,v in [(0x2181,addr&255),(0x2182,addr>>8),(0x2183,0),(0x4300,direction),(0x4301,0x80),(0x4302,addr&255),(0x4303,addr>>8),(0x4304,0x40),(0x4305,n&255),(0x4306,n>>8),(0x420b,1)]:c.store(a,v)
 else:
  source,dest=(0x7e0000+addr,0x400000+addr) if direction else (0x400000+addr,0x7e0000+addr)
  c.emit(0xc2,0x20)
  for off in range(0,n-1,2):c.addr(0xaf,source+off,3).addr(0x8f,dest+off,3)
  c.emit(0xe2,0x20)
  if n&1:c.addr(0xaf,source+n-1,3).addr(0x8f,dest+n-1,3)

def make(job, returned="all", omit=None, context=False):
 load=lambda part:json.loads((R/'contracts/private'/f'job{job}-{part}.json').read_text())
 wide,oam,combined=load('wide'),load('oam'),load('combined');case=dict(combined);case['original_path']=wide['original_path']+oam['original_path'];case['cartridge_or_unmapped_data_events']=wide['cartridge_or_unmapped_data_events']+oam['cartridge_or_unmapped_data_events'];case['math_transactions']=wide['math_transactions']+oam['math_transactions']
 for k in ['a','x','y','p','d','dbr','e']:assert wide['expected'][k]==oam['entry'][k],('interpartition register',k)
 rom,private,meta=generate(case,'sa1');c,w,s=Code(),Code(),Code();r=case['entry']
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a,v in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2100,0x80),(0x2229,255),(0x2226,0x80),(0x2203,4),(0x2204,0x80),(0x3200,0),(0x3201,0),(0x3202,0)]:c.store(a,v)
 c.store(0x2200,0);c.addr(0x5c,0x7f0000,3)
 w.label('ready');w.addr(0xad,0x3202).imm(0xc9,1).branch(0xd0,'ready')
 w.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28)
 if context:
  callpos=len(w.b);w.addr(0x22,0,3);callerreturn=0x7f0000+len(w.b);w.emit(0xe2,0x20).imm(0xa9,255).addr(0x8f,0x002fff,3).emit(0xdb)
 startpc=0x7f0000+len(w.b)
 if context:w.b[callpos+1:callpos+4]=startpc.to_bytes(3,'little')
 w.addr(0x8f,0x003204,3).addr(0x8e,0x3206).addr(0x8c,0x3208).emit(0x08,0xe2,0x20,0x68).addr(0x8f,0x00320a,3)
 if context:
  for i in range(7):w.addr(0xad,0x4300+i).addr(0x8d,0x3220+i)
 ins=spans(a for a,v in case['input_bytes']);return_addresses={a for a,v in case['expected_writes']}
 if returned=='consumers':
  evidence=json.loads((R.parent/'sfc-live-contract-20261009/evidence/residency-analysis.json').read_text());visible=set()
  for key,value in evidence['exports'].items():
   if key.startswith(f'job{job}:') and (key==f'job{job}:outside' or ':DMA_' in key):
    for lo,hi in value['ranges']:visible.update(range(int(lo,16)-0x7e0000,int(hi,16)-0x7e0000+1))
  assert visible<=return_addresses and len(visible)==(633 if job==1 else 634);return_addresses=visible
 assert returned in ['all','consumers']
 case['return_addresses']=sorted(return_addresses)
 actual_returns=return_addresses-({omit} if omit is not None else set());outs=spans(actual_returns)
 for a,b in ins:copy(w,0x80,b-a+1,a)
 if context:w.store(0x2202,0x80);w.addr(0xee,0x3200)
 else:w.store(0x3200,1)
 w.label('done');w.addr(0xad,0x2300).branch(0x10,'done')
 for a,b in outs:copy(w,0,b-a+1,a)
 if context:
  for i in range(7):w.addr(0xad,0x3220+i).addr(0x8d,0x4300+i)
 w.emit(0xc2,0x30).addr(0xae,0x320e).addr(0xac,0x3210).emit(0xe2,0x20).addr(0xad,0x3212).emit(0x48,0xc2,0x20).addr(0xad,0x320c).emit(0x28)
 if context:endpc=callerreturn;w.emit(0x6b)
 else:endpc=0x7f0000+len(w.b);w.emit(0xe2,0x20).imm(0xa9,255).addr(0x8f,0x002fff,3).emit(0xdb)
 s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a,0xe2,0x20)
 for a,v in [(0x222a,255),(0x2227,0x80),(0x2225,0),(0x2250,0),(0x0202,1)]:s.store(a,v)
 s.label('request');s.addr(0xad,0x0200)
 if context:s.addr(0xcd,0x0201).branch(0xf0,'request');s.addr(0x8d,0x0203)
 else:s.imm(0xc9,1).branch(0xd0,'request')
 s.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0x6000,2).emit(0x5b).addr(0xae,0x0206).addr(0xac,0x0208).emit(0xe2,0x20).addr(0xad,0x020a).emit(0x48,0xc2,0x20).addr(0xad,0x0204).emit(0x28)
 s.addr(0x22,wide['entry']['pbr']<<16|wide['entry']['pc'],3);interpc=0x108200+len(s.b);s.addr(0x22,oam['entry']['pbr']<<16|oam['entry']['pc'],3);returnpc=0x108200+len(s.b)
 s.addr(0x8d,0x020c).addr(0x8e,0x020e).addr(0x8c,0x0210).emit(0x08,0xe2,0x20,0x68).addr(0x8d,0x0212)
 if context:s.addr(0xad,0x0203).addr(0x8d,0x0201)
 s.imm(0xa9,0x80).addr(0x8f,0x002209,3)
 if context:s.addr(0x4c,0x8200+s.labels['request'])
 else:s.emit(0xdb)
 cb,wb,sb=c.finish(),w.finish(),s.finish();assert len(cb)<256 and len(sb)<256 and len(wb)<65536
 rom[0x80000:0x80100]=bytes([0xea])*256;rom[0x80000:0x80000+len(cb)]=cb;rom[0x80200:0x80300]=bytes([0xea])*256;rom[0x80200:0x80200+len(sb)]=sb;rom[0x90000:0xa0000]=bytes([0xea])*65536;rom[0x90000:0x90000+len(wb)]=wb
 rom[0xfff00:0xfff14]=struct.pack('<IIIII',wide['entry']['pbr']<<16|wide['entry']['pc'],returnpc,0x400,startpc,endpc)
 meta.update({'mode':'combined','context_preservation':context,'DMA_channel0_registers_preserved':context,'caller_RTL_included':context,'worker_rearm_loop':context,'WRAM_port_contract':'exclusive scratch port; original sampled window has no $2180 access; address not restored','return_pc':returnpc,'interface_start_pc':startpc,'interface_end_pc':endpc,'interpartition_jsl_pc':interpc,'SCPU_WRAM_code_bytes':len(wb),'input_spans':ins,'return_all_written_spans':outs,'input_bytes':len(case['input_bytes']),'returned_bytes':len(actual_returns),'return_contract':returned,'omitted_return_negative':omit is not None,'cold_ready_excluded':True,'dynamic_register_input_output':True})
 return rom,private,meta,case
