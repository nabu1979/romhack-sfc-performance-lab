#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os
import json,collections,hashlib
from pathlib import Path
R=Path(os.environ.get("SFC_RESIDENT_WORK", Path(__file__).resolve().parent));P=R/'private'
a=json.loads((P/'wide-A1.json').read_text());o=json.loads((P/'oam-A1.json').read_text());off=json.loads((P/'wide-off.json').read_text());rep=json.loads((P/'wide-A2.json').read_text());t=a['candidate_timing_experiment'];live=t['candidate_access_observation']['private_live_contract'];steps=live['steps'];events=live['events'];wr=t['records'][0];orr=o['candidate_timing_experiment']['records'][0]
def region(i):
 s=steps[i];c=s['clock']
 if wr['arm_clock']<=c<wr['end_clock']:return 'interrupt' if s['owner']==2 else 'wide'
 if orr['arm_clock']<=c<orr['end_clock']:return 'oam'
 if len(t['records'])>1 and c>=t['records'][1]['arm_clock']:return 'later_wide_partial'
 return 'outside'
def canonical(addr):
 bank=addr>>16;offset=addr&65535
 if bank in (0x7e,0x7f):return addr
 if bank&0x7f<0x40 and offset<0x2000:return 0x7e0000+offset
 return None
def ranges(addrs):
 out=[]
 for n in sorted(addrs):
  if out and n==out[-1][1]+1:out[-1][1]=n
  else:out.append([n,n])
 return [[f'{a:06x}',f'{b:06x}'] for a,b in out]
summary={}; boundary={}
for tag,rec in [('wide',wr),('oam',orr)]:
 for key in ['arm_clock','begin_clock','end_clock']:
  hit=[s for s in steps if s['clock']==rec[key]];boundary[tag+'_'+key]=hit[0]['regs'] if hit else None
 es=[e for e in events if region(e['step'])==tag];reads={canonical(e['addr']) for e in es if not e['write'] and e['kind']==0};writes={canonical(e['addr']) for e in es if e['write'] and e['kind']==0};reads.discard(None);writes.discard(None)
 seen=set();first=set();same=0;last={};rom=set()
 for e in es:
  ad=canonical(e['addr'])
  if ad is not None:
   if e['write']:
    if ad in last and last[ad]==e['value']:same+=1
    seen.add(ad);last[ad]=e['value']
   elif e['kind']==0 and ad not in seen:first.add(ad)
  elif e['kind']==0 and ((e['addr']&65535)>=0x8000 or e['addr']>>16>=0x40):rom.add(e['addr'])
 pcs=collections.Counter((s['regs']['pbr']<<16)|s['regs']['pc'] for i,s in enumerate(steps) if region(i)==tag)
 summary[tag]={'data_reads_unique':len(reads),'data_writes_unique':len(writes),'read_ranges':ranges(reads),'write_ranges':ranges(writes),'first_data_reads_unique':len(first),'first_data_read_ranges':ranges(first),'same_value_rewrites_after_local_write':same,'cartridge_data_addresses':ranges(rom),'unique_instruction_pcs':len(pcs),'hot_pcs':[[f'{p:06x}',n] for p,n in pcs.most_common(20)]}
# Version every CPU write, including same-value writes. GDMA descriptors are
# inserted immediately after their triggering CPU write. Only forward A->PPU
# transfers are supported here; reject any unobserved writer/indirect port.
assert not live['overflow'] and not live['hdma_enabled_observed']
last={};imports=collections.defaultdict(set);exports=collections.defaultdict(set);handoff=set();censored=set();dma_by_event=collections.defaultdict(list)
for d in live['dma']:
 assert not d['control']&0x80 and all((d['b_addr']+off)&255!=0x80 for off in [[0],[0,1],[0,0],[0,0,1,1],[0,1,2,3],[0,1,0,1],[0,0],[0,0,1,1]][d['control']&7])
 dma_by_event[d['after_event_count']].append(d)
assert {d['step'] for d in live['dma']}=={i for i,s in enumerate(steps) if s['dma_cycles']}
def consume(ad,tag):
 src=last.get(ad)
 if src and src[0] in ('wide','oam') and tag!=src[0]:exports[src[0]+':'+tag].add(ad)
for ordinal,e in enumerate(events,1):
 i=e['step'];ad=canonical(e['addr']);tag=region(i)
 if ((e['addr']>>16)&0x7f)<0x40:assert e['addr']&65535!=0x2180
 if ad is not None:
  if e['write']:last[ad]=(tag,i,e['value'],e['kind'])
  else:
   src=last.get(ad)
   if tag in ('wide','oam') and e['kind']==0:
    if not src:imports[tag+':anchor_or_unobserved'].add(ad)
    elif src[0]!=tag:imports[tag+':'+src[0]].add(ad)
    if tag=='oam' and src and src[0]=='wide':handoff.add(ad)
   consume(ad,tag)
 for d in dma_by_event[ordinal]:
  advance=0 if d['control']&8 else (-1 if d['control']&16 else 1)
  for n in range(d['bytes']):
   addr=(d['source']&0xff0000)|((d['source']+n*advance)&65535);canon=canonical(addr)
   if canon is not None:consume(canon,'DMA_to_'+format(0x2100+d['b_addr'],'04x'))
for ad,src in last.items():
 if src[0] in ('wide','oam'):censored.add(ad)
output={'schema_version':1,'scope':'one recovered anchor, 3 runFrame calls; ordered CPU values plus forward GDMA source descriptors; no HDMA enabled or WRAM-port access observed','trace_steps':len(steps),'trace_events':len(events),'overflow':live['overflow'],'full_serialized_sha256':t['final_serialized_machine_sha256'],'repeat_equal':a==rep,'trace_sha256':hashlib.sha256((P/'wide-A1.json').read_bytes()).hexdigest(),'boundaries':boundary,'candidates':summary,'imports':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in imports.items()},'exports':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in exports.items()},'wide_to_oam_versions':len(handoff),'dma_descriptors':live['dma'],'gdma_steps':sum(bool(s['dma_cycles']) for s in steps),'right_censored_candidate_written_bytes':len(censored)}
t['candidate_access_observation']['private_live_contract']=None;output['all_report_fields_match_trace_off']=a==off
(R/'evidence/live-contract-analysis.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps({k:v for k,v in output.items() if k not in ('candidates','imports','exports','boundaries')},indent=2));print('boundaries',boundary);print('imports',{k:len(v) for k,v in imports.items()});print('exports',{k:len(v) for k,v in exports.items()});print('candidates',summary)
