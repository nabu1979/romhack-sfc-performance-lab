#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Two real sampled jobs, cold-union initialization and only eight fresh bytes.
Generated ROM and input literals stay private. Dataflow, not natural game pacing.
"""
import json,struct,sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent; P=ROOT.parent
sys.path.insert(0,str(P))
from make_combined_fixture import make,spans,copy,Code

def make_resident():
 fixtures=[make(j,'consumers',context=True) for j in [1,2]]
 rom,private,base,c1=fixtures[0];c2=fixtures[1][3];cases=[c1,c2]
 fresh={0x20,0x21,0x28,0x29,0x4e,0x4f,0x50,0x51}
 i1,i2,w1=dict(c1['input_bytes']),dict(c2['input_bytes']),dict(c1['expected_writes'])
 earlier={a:v for a,v in i2.items() if a not in w1 and a not in fresh}
 overlap=set(i1)&set(earlier);assert all(i1[a]==earlier[a] for a in overlap)
 cold={**i1,**earlier};prior=(set(i2)&set(w1))-fresh
 assert len(cold)==1890 and len(earlier)==1244 and len(prior)==454 and len(overlap)==860
 assert all(w1[a]==i2[a] for a in prior)
 private=struct.pack('<4sH',b'KRN1',len(cold))+b''.join(struct.pack('<HB',a,v) for a,v in sorted(cold.items()))
 c1['cold_initial_bytes']=sorted(cold.items());c2['fresh_addresses']=sorted(fresh)
 # Same relocation and actual game entrypoints across both jobs.
 assert fixtures[0][2]['entry_pc']==fixtures[1][2]['entry_pc']
 s=Code();s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a,0xe2,0x20)
 for a,v in [(0x222a,255),(0x2227,0x80),(0x2225,0),(0x2250,0),(0x0202,1)]:s.store(a,v)
 s.label('request');s.addr(0xad,0x0200).addr(0xcd,0x0201).branch(0xf0,'request');s.addr(0x8d,0x0203)
 s.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0x6000,2).emit(0x5b).addr(0xae,0x0206).addr(0xac,0x0208).emit(0xe2,0x20).addr(0xad,0x020a).emit(0x48,0xc2,0x20).addr(0xad,0x0204).emit(0x28)
 s.addr(0x22,base['entry_pc'],3); interpc=0x108200+len(s.b)
 oam=json.loads((P/'contracts/private/job1-oam.json').read_text());s.addr(0x22,oam['entry']['pbr']<<16|oam['entry']['pc'],3);returnpc=0x108200+len(s.b)
 s.addr(0x8d,0x020c).addr(0x8e,0x020e).addr(0x8c,0x0210).emit(0x08,0xe2,0x20,0x68).addr(0x8d,0x0212)
 s.addr(0xad,0x0203).addr(0x8d,0x0201).imm(0xa9,0x80).addr(0x8f,0x002209,3).addr(0x4c,0x8200+s.labels['request'])
 sb=s.finish();assert len(sb)<256
 w=Code();jumps=[]
 def jump(label,op=0x5c):
  jumps.append((len(w.b)+1,label));w.addr(op,0,3)
 def seed_registers(case):
  r=case['entry'];w.emit(0xe2,0x20).imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28)
 def marker(n):w.emit(0xe2,0x20).imm(0xa9,n).addr(0x8f,0x002fff,3)
 w.label('ready');w.addr(0xad,0x3202).imm(0xc9,1).branch(0xd0,'ready')
 # Actual CPU copies seed the cold union in BW-RAM before either measured call.
 cold_start=0x7f8000+len(w.b)
 for a,b in spans(cold):copy(w,0x80,b-a+1,a)
 for i in range(7):w.store(0x4300+i,255)
 cold_end=0x7f8000+len(w.b)
 seed_registers(c1);jump('function',0x22);endpcs=[0x7f8000+len(w.b)];marker(1)
 # Only the eight observed outside writes occur between jobs.
 # All candidate-owned BW-RAM remains live, including unexported first-job writes.
 reseed_start=0x7f8000+len(w.b)
 for addr,val in c2['input_bytes']:
  if addr not in fresh:continue
  w.imm(0xa9,val).addr(0x8f,0x7e0000+addr,3)
 dma_seeds=[[255]*7,[0x00,0x80,0x56,0x34,0x7e,0x12,0x01]]
 for i,val in enumerate(dma_seeds[1]):w.store(0x4300+i,val)
 reseed_end=0x7f8000+len(w.b)
 seed_registers(c2);jump('function',0x22);endpcs.append(0x7f8000+len(w.b));marker(2);marker(255);w.emit(0xdb)
 w.label('function');startpc=0x7f8000+len(w.b)
 w.addr(0x8f,0x003204,3).addr(0x8e,0x3206).addr(0x8c,0x3208).emit(0x08,0xe2,0x20,0x68).addr(0x8f,0x00320a,3)
 for i in range(7):w.addr(0xad,0x4300+i).addr(0x8d,0x3220+i)
 w.addr(0xad,0x3200).branch(0xf0,'input1');jump('input2')
 w.label('input1')
 for a,b in spans(a for a,v in c1['input_bytes']):copy(w,0x80,b-a+1,a)
 jump('submit');w.label('input2')
 for a,b in spans(fresh):copy(w,0x80,b-a+1,a)
 w.label('submit');w.store(0x2202,0x80);w.addr(0xee,0x3200)
 w.label('done');w.addr(0xad,0x2300).branch(0x10,'done')
 w.addr(0xad,0x3200).imm(0xc9,1).branch(0xf0,'return1');jump('return2')
 w.label('return1')
 for a,b in spans(c1['return_addresses']):copy(w,0,b-a+1,a)
 jump('restore');w.label('return2')
 for a,b in spans(c2['return_addresses']):copy(w,0,b-a+1,a)
 w.label('restore')
 for i in range(7):w.addr(0xad,0x3220+i).addr(0x8d,0x4300+i)
 w.emit(0xc2,0x30).addr(0xae,0x320e).addr(0xac,0x3210).emit(0xe2,0x20).addr(0xad,0x3212).emit(0x48,0xc2,0x20).addr(0xad,0x320c).emit(0x28,0x6b)
 for pos,label in jumps:w.b[pos:pos+3]=(0x7f8000+w.labels[label]).to_bytes(3,'little')
 wb=w.finish();assert len(wb)<65536
 rom[0x80200:0x80300]=bytes([0xea])*256;rom[0x80200:0x80200+len(sb)]=sb
 rom[0x90000:0xa0000]=bytes([0xea])*65536;rom[0x90000:0x90000+len(wb)]=wb
 # Relocate the bootstrap jump as well as all self-authored helper addresses.
 boot=rom[0x80000:0x80100];old=bytes([0x5c,0,0,0x7f]);assert boot.count(old)==1
 pos=0x80000+boot.index(old);rom[pos:pos+4]=bytes([0x5c,0,0x80,0x7f])
 assert len(wb)<=0x8000
 rom[0xfff00:0xfff28]=struct.pack('<IIIIIIIIII',base['entry_pc'],returnpc,0x400,startpc,*endpcs,cold_start,cold_end,len(wb),0x7f8000)
 meta={**base,'mode':'two-invocation-resident-chain','interpartition_jsl_pc':interpc,'return_pc':returnpc,'interface_start_pc':startpc,'interface_end_pcs':endpcs,'SCPU_WRAM_code_bytes':len(wb),'SCPU_WRAM_code_base':0x7f8000,'SCPU_WRAM_code_install_bytes':len(wb),'full_bank_code_copy':False,'SA1_worker_code_bytes':len(sb),'dma_seeds':dma_seeds,'jobs':[1,2],'logical_input_bytes':[len(c['input_bytes']) for c in cases],'input_bytes':[1506,8],'returned_bytes':[len(c['return_addresses']) for c in cases],'CPU_fresh_update_pc_range':[reseed_start,reseed_end],'outside_fresh_updates_excluded':True,'cold_copy_pc_range':[cold_start,cold_end],'cold_copy_bytes':len(cold),'cold_initial_overlap_bytes':len(overlap),'cold_extra_beyond_job1_bytes':len(cold)-len(i1),'cold_copy_includes_DMA0_seed_restore':True,'reset_between_jobs':False,'cold_ready_excluded':True,'outer_JSL_excluded':True,'function_RTL_included':True,'worker_rearm_loop':True,'WRAM_port_contract':'exclusive scratch port; original sampled window has no $2180 access; address not restored','scope':'two real sampled jobs chained through resident BW-RAM; only eight outside writes merged before job2; dataflow only, no natural game PPU/NMI continuation'}
 for stale in ['interface_end_pc','input_spans','return_all_written_spans','context_preservation','omitted_return_negative']:
  meta.pop(stale,None)
 meta['per_job_copy_shapes']=[{'job':j,'input_spans':spans((a for a,v in case['input_bytes']) if j==1 else fresh),'return_spans':spans(case['return_addresses'])} for j,case in enumerate(cases,1)]
 meta['tested_context_fields']=['A','X','Y','P','D','DB','S','E','DMA0_4300_through_4306']
 return rom,private,meta,cases
