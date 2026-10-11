#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only audit of the finite FF6 JP 520-frame, all-five-palette capture.

Reads caller-supplied private artifacts. Writes only --out (aggregate JSON).
No emulator, ROM patch, repository edit, proprietary payload, or network use.
The fixed addresses/hashes describe one reviewed source continuation; passing
this audit is not admission of a live SA-1 hook or arbitrary pointer contracts.
"""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json
import argparse,sys
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--prefix',type=Path,required=True,help='Existing expanded private capture stem')
parser.add_argument('--rom',type=Path,required=True,help='Immutable normalized FF6 JP original')
parser.add_argument('--compare-prefix',type=Path,help='Earlier natural capture stem for final endpoint comparison')
parser.add_argument('--out',type=Path,required=True,help='Only written file: public-safe aggregate JSON')
args=parser.parse_args()
P=args.prefix; OLD=args.compare_prefix; ROM=args.rom; OUT=args.out
EXPECTED_SOURCE='7187333502021addc80ce27d5b0b4316dcac9318871e1c3ed5ed474b10177b65'
CODE_HASHES={
 (0x7189,0x72b0):'89244b3b9a887dd5cfe670d4cceaea1265f2265dfe2a16545d519caf8aa968ba',
 (0x72fd,0x7334):'2fd042787d40833f9dd4a84d4c468b925586ddafe5e947f84f566bb30db18616',
 (0x7334,0x73d1):'7e03a7a1bd4005c0a0210fbba674de18ab60b53a550b6009ec52ff0fc5f44552',
 (0x749b,0x74eb):'2f8dcf94c7599cf103ddd03b51ceb81338fa2d72aadbbe9363dfc8fae1078af9',
 (0x50a5,0x50dc):'72d65f52f33d5ac460f5da38250ee8c6996e2fa3b7c623a62a19330cf644cc85',
}
def fp(s):return Path(str(P)+s)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def offset(a):
 bank=a>>16;lo=a&65535
 if bank in (0x7e,0x7f):return a-0x7e0000
 if bank&0x7f<0x40 and lo<0x2000:return lo
 return None
bounds=[list(map(int,l.split())) for l in fp('.publication-boundaries.tsv').open()]
shadow={};gate=None;pub=None;pubs=[];jobs={};fail=[];failure_count=0;nmi=Counter();rows=0;complete=[];lastclock=-1;changes_pending=[];scratch_external=Counter();palette_external=Counter();palette_init=Counter();framejobs=defaultdict(list);active_events=Counter();lastpubjob=0
pairs=[(0x30c0,0x7bc5),(0x3040,0x7be5),(0x3060,0x7be5),(0x30e0,0x7c05),(0x30a0,0x7ba5)]
def req(c,name,detail=None):
 global failure_count
 if not c:
  failure_count+=1
  if len(fail)<100:fail.append([name,detail])
req(sha(ROM)==EXPECTED_SOURCE,'source_rom_identity')
summary=json.loads(fp('.observer-summary.json').read_text())
req(summary=={'nmi_entries':153,'irq_entries':0,'nmi_during_bridge':0,'irq_during_bridge':0,'publication_jobs':155,'final_job_active':False},'finite_observer_summary')
req([r[0] for r in bounds]==list(range(1,156)),'boundary_ids_1_through_155')
for r in bounds:
 req(len(r)==20,'boundary_shape')
 if len(r)!=20:continue
 en,ex=r[2:10],r[10:18]
 req(en[4]==ex[4]==0 and en[6]==ex[6]==0x7e and en[7]==ex[7]==0,'boundary_native_d_dbr',r[0])
 req(en[5]&0x3c==ex[5]&0x3c==4,'boundary_width_decimal_irq',r[0])
 req(ex[3]==(en[3]+2)&65535 and ex[1]==0 and ex[2]==32 and ex[5]&0x82==2,'boundary_exit_shape',r[0])
for ln,line in enumerate(fp('.publication.tsv').open(),1):
 frame,pc,a,v,w,o,d,j,act,clock=map(int,line.split());rows+=1;off=offset(a)
 req(clock>=lastclock,'clock_order',ln);lastclock=clock
 if off==0x17:
  if w:
   req(not act,'gate_write_inside_root',j)
   if v:
    req(v==0x81 and pc==0x7e718f and d==o==0,'publish_site',ln)
    req(pub is None or pub['clear_clock'] is not None,'publish_pending',ln)
    pub={'frame':frame,'clock':clock,'after_job':j,'new_jobs':list(range(lastpubjob+1,j+1)),'dma_count':0,'dma_offsets':[],'clear_clock':None,'first_dma_clock':None,'last_dma_clock':None}
    req(len(pub['new_jobs']) in (0,5),'publication_batch_size',pub['new_jobs'])
    lastpubjob=j;pubs.append(pub)
   elif pc==0x7e71e5:
    nmi['clears']+=1;req(d==1 and o==0,'clear_context',ln)
    if pub is not None and pub['clear_clock'] is None:
     pub['clear_clock']=clock
     req(pub['dma_offsets']==list(range(0x3000,0x3200)),'512B_DMA_contiguous_order',len(pubs))
    else:nmi['clears_without_ready']+=1
   else:req(j==0 and pc in (0xc00545,0x7e77bf),'initial_gate_clear_site',ln)
   gate=v
  else:
   req(gate is not None and v==gate,'all_gate_reads_match_last_write',ln)
  if not w and pc==0x7e71d5:
   nmi['reads']+=1;nmi[f'read_value_{v}']+=1;req(v==gate,'gate_shadow',ln)
 if act:
  if j not in jobs:
   word=lambda x:shadow[x]|shadow[x+1]<<8
   jobs[j]={'frame':frame,'dst':word(0xe0),'src':word(0xe3),'fade':word(0xf1),'first_clock':clock,'last_clock':clock,'palette_writes':[],'scratch_writes':set(),'other_writes':[],'input_dp_writes':[]}
   framejobs[frame].append(j)
  job=jobs[j];job['last_clock']=clock
  req(gate==0,'active_gate0',[j,gate]);req(o==d==0,'active_foreign',[j,o,d]);active_events[f'origin{o}/depth{d}']+=1
  if w:
   if 0x3000<=off<0x3200:job['palette_writes'].append(off);req(pc==0x7e7346,'palette_root_site',j)
   elif 0xe7<=off<=0xf0:job['scratch_writes'].add(off)
   else:job['other_writes'].append(off)
 if off is not None and 0x3000<=off<0x3200:
  if w:
   if pub is not None and pub['clear_clock'] is None:changes_pending.append([frame,pc,off,j])
   if not act:
    (palette_external if j else palette_init)[hex(pc)]+=1
  if o==1:
   req(not w and d==1 and gate==0x81 and not act and pc==0x7e72af,'palette_dma_context',ln)
   req(off in shadow and shadow[off]==v,'dma_equals_latest_write',ln)
   req(pub is not None and pub['clear_clock'] is None,'dma_has_pending',ln)
   if pub is not None:
    pub['dma_count']+=1;pub['dma_offsets'].append(off)
    if pub['first_dma_clock'] is None:pub['first_dma_clock']=clock
    pub['last_dma_clock']=clock
 if off is not None and 0xe0<=off<=0xf2 and d: req(not w,'nmi_shared_scratch_write',[ln,hex(pc),hex(off)])
 if off is not None and 0xe7<=off<=0xf0 and not act and j and w:scratch_external[hex(pc)]+=1
 if w and off is not None:shadow[off]=v
for j,v in jobs.items():
 exp=pairs[(j-1)%5]
 req((v['dst'],v['src'])==exp,'all5_pointer_sequence',j)
 req(v['fade']==31-(j-1)//5,'natural_fade_sequence',j)
 req(v['palette_writes']==list(range(v['dst'],v['dst']+32)),'job_32B_order',j)
 req(v['scratch_writes']==set(range(0xe7,0xf1)),'job_scratch_exact',j)
 req(not v['other_writes'],'job_other_watch_writes',[j,v['other_writes']])
 req(bounds[j-1][3]==((j-1)%5)*2,'slot_x',j)
 req(bounds[j-1][18:]==[0x7e731e]*2,'return_pc',j)
 v['palette_writes_count']=len(v.pop('palette_writes'));v['scratch_write_bytes']=len(v.pop('scratch_writes'));v.pop('input_dp_writes')
req(not changes_pending,'palette_mutation_while_published',changes_pending[:10])
req(len(jobs)==len(bounds)==155,'job_count')
req(len(framejobs)==31 and all(len(v)==5 for v in framejobs.values()),'five_per_job_frame')
req([p['after_job'] for p in pubs if p['new_jobs']]==list(range(5,156,5)),'five_job_batch_publish')
completed=[p for p in pubs if p['clear_clock'] is not None];pending=[p for p in pubs if p['clear_clock'] is None]
req(len(completed)==150 and len(pending)==1 and pending[0]['dma_count']==0,'final_pending')
job_transfer_events=sum(1 for _ in fp('.job-transfer.tsv').open())
req(job_transfer_events==0,'no_hardware_transfer_inside_root')
req(nmi==Counter({'reads':153,'read_value_129':150,'clears':153,'read_value_0':3,'clears_without_ready':3}),'nmi_observations_match_summary')
for p in pubs:p.pop('dma_offsets')
cases=[]
for i in range(10):
 b=fp(f'.case{i}.input').read_bytes();e=fp(f'.case{i}.output').read_bytes();m=json.loads(fp(f'.case{i}.json').read_text());s=m['entry'][3];dst=int.from_bytes(b[0xe0:0xe2],'little');allowed=set(range(dst,dst+32))|set(range(0xe7,0xf1))|{s,s-1};changes=[a for a,(x,y) in enumerate(zip(b,e)) if x!=y]
 req(len(b)==len(e)==0x20000,'case_full_wram_size',i)
 req(m['entry']==bounds[i][2:10] and m['exit']==bounds[i][10:18] and m['return_pc']==0x7e731e,'case_boundary_matches_full_trace',i)
 req(int.from_bytes(b[0:2],'little')==0,'case_zero_index',i)
 req((dst,int.from_bytes(b[0xe3:0xe5],'little'))==pairs[i%5],'case_pointer_pair',i)
 req(all(a in allowed for a in changes),'case_full_wram_changes',i)
 req(b[0x17]==e[0x17]==b[0x31]==0,'case_gate_hdma0',i)
 req(b[s+1:s+3]==bytes.fromhex('1d73') and b[s+3:s+5]==bytes.fromhex('c774') and b[s+7:s+9]==bytes.fromhex('b750'),'stack_continuation',i)
 cases.append({'case':i,'frame':json.loads(fp(f'.case{i}.frames.json').read_text()),'slot':m['entry'][1],'dst':f'7E:{dst:04X}','src':f"7E:{int.from_bytes(b[0xe3:0xe5],'little'):04X}",'fade':int.from_bytes(b[0xf1:0xf3],'little'),'full_wram_changes_confined':all(a in allowed for a in changes),'HDMA_pending_mask':b[0x31],'gate':b[0x17]})
noninterference={s:fp(s).read_bytes()==Path(str(OLD)+s).read_bytes() for s in ['.wram','.ppm','.save-final','.save-file','.save-reloaded']} if OLD else {}
req(all(noninterference.values()),'expanded_watch_same_endpoints')
b=fp('.case0.input').read_bytes();code_hashes={f'{start:04X}-{end-1:04X}':hashlib.sha256(b[start:end]).hexdigest() for start,end in [(0x7189,0x72b0),(0x72fd,0x7334),(0x7334,0x73d1),(0x749b,0x74eb),(0x50a5,0x50dc)]}
for (start,end),expected in CODE_HASHES.items():req(hashlib.sha256(b[start:end]).hexdigest()==expected,'reviewed_code_hash',hex(start))
for i in range(10):
 for start,end in CODE_HASHES:req(b[start:end]==fp(f'.case{i}.input').read_bytes()[start:end],'code_stable',i)
result={'scope':'Independent read-only static and existing-capture audit. No emulator run, hook, ROM modification or repository write by this audit. Captures were supplied by the coordinating task.','passed':failure_count==0,'failure_count':failure_count,'failure_examples':fail,'source_rom_sha256':sha(ROM),'trace_rows':rows,'root_jobs':len(jobs),'job_frames':len(framejobs),'job_frame_range':[min(framejobs),max(framejobs)],'publication_transactions':len(pubs),'completed_publications':len(completed),'completed_palette_dma_bytes':sum(p['dma_count'] for p in completed),'publication_batch_histogram':dict(Counter(len(p['new_jobs']) for p in pubs)),'pending_publications':pending,'nmi':dict(nmi),'active_events':dict(active_events),'hardware_transfer_inside_roots':job_transfer_events,'palette_mutations_pending_publication':len(changes_pending),'root_palette_writes':sum(j['palette_writes_count'] for j in jobs.values()),'pointer_pairs':[{'slot':i*2,'dst':f'7E:{d:04X}','src':f'7E:{s:04X}','bytes':32,'jobs':sum((j['dst'],j['src'])==(d,s) for j in jobs.values())} for i,(d,s) in enumerate(pairs)],'postfirstjob_palette_nonroot_write_sites':dict(palette_external),'postfirstjob_scratch_nonroot_write_sites':dict(scratch_external),'cases':cases,'noninterference_endpoints':noninterference,'noninterference_comparison_performed':OLD is not None,'captured_code_region_sha256':code_hashes,'input_sha256':{s:sha(fp(s)) for s in ['.publication.tsv','.publication-boundaries.tsv','.observer-summary.json','.job-transfer.tsv']},'job_data_sha256':hashlib.sha256(json.dumps(jobs,sort_keys=True).encode()).hexdigest(),'completed_last_root_watch_to_publish_clocks':{'min':min(p['clock']-jobs[p['after_job']]['last_clock'] for p in pubs if p['new_jobs']),'max':max(p['clock']-jobs[p['after_job']]['last_clock'] for p in pubs if p['new_jobs'])},'limitations':['Gaps start at final watched root access, not RTS.','No induced worker delay or partial-copyback preemption.','Caller/NMI static analysis and finite observations do not prove full-game safe operation.','Hardware HDMA state during hypothetical delay not established by a zero pending mask alone.']}
OUT.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'passed':result['passed'],'failure_count':failure_count,'root_jobs':len(jobs),'completed_publications':len(completed),'completed_palette_dma_bytes':result['completed_palette_dma_bytes']}))
sys.exit(0 if result['passed'] else 1)
