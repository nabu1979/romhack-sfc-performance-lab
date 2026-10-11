#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Checked two-hop ROM input and bounded linear WRAM/BW-RAM output.

Addresses, bank choices, sizes and bounds come from the reviewed title profile.
This proves neither interrupt ownership nor live integration by itself.
"""
import copy
from core import require

def validate_dynamic(p):
 d=p['dynamic_transfer'];a=p['abi'];q=d['descriptor']
 require(d['kind']=='rom-y-counted-output16' and q['index']=='y','unsupported dynamic range kind')
 require(a['pass_registers']=='a-x-y-p','dynamic range guard requires captured full A/X/Y/P')
 require(a['entry_dbr']==a['worker_dbr']==q['bank'],'descriptor bank must equal both DBR contracts')
 require(p['kernel']['entry_mx']==[False,False] and a['exit_mx']==[False,False],'dynamic prototype requires M16/X16')
 require(a.get('entry_decimal') is False,'decimal-mode contract required')
 require(all(isinstance(q[k],int) and 0<=q[k]<0x100 for k in ['source_pointer_offset','destination_offset']),'descriptor offsets out of range')
 require(q['count_offset']==0 and q['data_offset']==2 and q['count_encoding']=='byte-length-minus-one','unsupported source count encoding')
 require(0<=q['source_bank']<=0x3f and (q['source_bank']+1)*0x8000<=p['source']['bytes'],'source bank outside original unmapped LoROM file')
 require((q['bank']&0x7f)+1<=p['source']['bytes']//0x8000,'descriptor bank would alias expanded ROM')
 require(d['alignment']==2 and d['region']=='bwram' and d['mapping']=='same-offset-linear','unsupported dynamic output strategy')
 lo,hi=d['wram_bounds'];require(0<=lo<hi<=0xfffe and not((lo|hi)&1),'dynamic WRAM bounds must be even and nonwrapping')
 require(0<d['max_bytes']<=0x2000 and d['max_bytes']%2==0,'dynamic maximum invalid')
 require(d['guard_failure']=='reject-preserve-caller','no live fallback adapter admitted')
 require(d.get('forbidden_wram_ranges'),'explicit stack/scratch exclusion required')
 for x,y in d['forbidden_wram_ranges']:require(0<=x<y<=0x10000,'forbidden range invalid')
 require(not p.get('_resolved_for_verification'),'resolved observation contract cannot be emitted')
 require(d['input_a_range'][0]==0 and 0<d['input_a_range'][1]<0xffff,'unsupported input-A bounds')

def resolve_dynamic(p,rom,regs):
 validate_dynamic(p);d=p['dynamic_transfer'];q=d['descriptor'];y=regs[2]
 require(not regs[7] and not(regs[5]&0x38),'dynamic entry E/M/X/decimal not admitted')
 require(regs[4]==p['abi']['entry_d'] and regs[6]==q['bank'],'dynamic entry D/DBR mismatch')
 require(d['input_a_range'][0]<=regs[0]<=d['input_a_range'][1],'input A outside audited range')
 top=0xffff-max(q['source_pointer_offset'],q['destination_offset'])-1
 require(0x8000<=y<=top,'descriptor must lie wholly in LoROM ROM window')
 base=(q['bank']&0x7f)*0x8000+(y&0x7fff)
 def word(off):require(off+2<=len(rom),'read outside source ROM');return int.from_bytes(rom[off:off+2],'little')
 pointer=word(base+q['source_pointer_offset']);start=word(base+q['destination_offset'])
 require(0x8000<=pointer<=0xfffd,'source count outside ROM window')
 source_file=q['source_bank']*0x8000+(pointer&0x7fff);count=word(source_file);n=count+1
 require(count&1 and 0<n<=d['max_bytes'],'source count must encode a bounded even byte length')
 require(pointer+q['data_offset']+n<=0xffff,'source payload crosses ROM bank')
 end=start+n;lo,hi=d['wram_bounds'];require(lo<=start<end<=hi and not(start&1),'destination unbounded/odd/overflow')
 for x,y2 in d['forbidden_wram_ranges']:require(end<=x or start>=y2,'destination overlaps stack/scratch exclusion')
 return {'start':start,'end':end,'bytes':n,'source_pointer':pointer,'source_count':count,'source_file_offset':source_file,'source_bus_range':(q['source_bank']<<16|pointer,2+n),'descriptor_bus_ranges':[(q['bank']<<16|y+off,2) for off in [q['source_pointer_offset'],q['destination_offset']]],'descriptor_file_offset':base,'entry_y':y}

def observation_profile(p,job):
 q=copy.deepcopy(p);q['_resolved_for_verification']=True;q['transfers']['outputs'].append({'region':'bwram','wram_offset':job['start'],'device_offset':job['start'],'bytes':job['bytes'],'method':'cpu16'});return q

def gate(c,op):
 label='range_ok_'+str(len(c.labels));c.branch(op,label).jump('guard_fail').label(label)

def emit_guard(c,p):
 d=p['dynamic_transfer'];q=d['descriptor'];lo,hi=d['wram_bounds'];top=0xffff-max(q['source_pointer_offset'],q['destination_offset'])-1
 c.emit(0xc2,0x30).addr(0x9c,0x321a).addr(0xad,0x320a).imm(0x29,0x38,2);gate(c,0xf0)
 c.addr(0xad,0x3204).imm(0xc9,d['input_a_range'][1]+1,2);gate(c,0x90)
 c.addr(0xac,0x3208).imm(0xc0,0x8000,2);gate(c,0xb0)
 c.imm(0xc0,top+1,2);gate(c,0x90)
 c.addr(0xb9,q['destination_offset']).addr(0x8d,0x3214).addr(0xb9,q['source_pointer_offset']).addr(0x8d,0x321c).imm(0xc9,0x8000,2);gate(c,0xb0)
 c.imm(0xc9,0xfffe,2);gate(c,0x90)
 c.emit(0xaa).addr(0xbf,q['source_bank']<<16,3).addr(0x8d,0x3218).imm(0x29,1,2);gate(c,0xd0)
 c.addr(0xad,0x3218).imm(0xc9,d['max_bytes'],2);gate(c,0x90)
 c.emit(0x1a).addr(0x8d,0x3218).emit(0x18).addr(0x6d,0x321c);gate(c,0x90)
 c.emit(0x18).imm(0x69,q['data_offset'],2);gate(c,0x90)
 c.addr(0xad,0x3214).imm(0x29,1,2);gate(c,0xf0)
 c.addr(0xad,0x3214).imm(0xc9,lo,2);gate(c,0xb0)
 c.emit(0x18).addr(0x6d,0x3218);gate(c,0x90)
 c.addr(0x8d,0x3216).imm(0xc9,hi+1,2);gate(c,0x90)
 for x,y in d['forbidden_wram_ranges']:
  if x>=hi or y<=lo:continue  # statically disjoint from all admitted outputs
  ok='excluded_'+str(len(c.labels))
  if y<0x10000:c.addr(0xad,0x3214).imm(0xc9,y,2).branch(0xb0,ok)
  c.addr(0xad,0x3216).imm(0xc9,x+1,2);gate(c,0x90);c.label(ok)
 c.emit(0xe2,0x20)

def emit_copy(c,to_device):
 require(not to_device,'ROM-input dynamic contract does not copy old WRAM input')
 start='dynamic_copy_'+str(len(c.labels));c.emit(0xc2,0x30).addr(0xae,0x3214).label(start).addr(0xbf,0x400000,3).addr(0x9f,0x7e0000,3).emit(0xe8,0xe8).addr(0xec,0x3216).branch(0x90,start).emit(0xe2,0x20)

def emit_rejection(c):
 c.label('guard_fail').emit(0xc2,0x30).imm(0xa9,1,2).addr(0x8d,0x321a).addr(0xae,0x3206).addr(0xac,0x3208).emit(0xe2,0x20).addr(0xad,0x320a).emit(0x48,0xc2,0x20).addr(0xad,0x3204).emit(0x28,0x6b)
