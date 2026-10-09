#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os
from pathlib import Path
import json,collections,hashlib
R=Path(os.environ.get("SFC_RESIDENT_WORK", Path(__file__).resolve().parent));P=R/'private'
a=json.loads((P/'6f-wide-A1.json').read_text());o=json.loads((P/'6f-oam-A1.json').read_text());off=json.loads((P/'6f-wide-off.json').read_text());repeat=json.loads((P/'6f-wide-A2.json').read_text());t=a['candidate_timing_experiment'];l=t['candidate_access_observation']['private_live_contract'];ot=o['candidate_timing_experiment'];ol=ot['candidate_access_observation']['private_live_contract'];steps=l['steps'];events=l['events'];assert events==ol['events'] and l['dma']==ol['dma'];assert [{k:v for k,v in z.items() if k not in ('owner','call_index')} for z in steps]==[{k:v for k,v in z.items() if k not in ('owner','call_index')} for z in ol['steps']];assert not l['overflow'] and not l['hdma_enabled_observed']
def canon(ad):
 b=ad>>16;q=ad&65535
 if b in (126,127):return ad
 if (b&127)<64 and q<8192:return 0x7e0000+q
 return None
def ranges(s):
 a=[]
 for n in sorted(s):
  if a and n==a[-1][1]+1:a[-1][1]=n
  else:a.append([n,n])
 return [[f'{x:06x}',f'{y:06x}'] for x,y in a]
labels=[]
for i,s in enumerate(steps):
 label=('outside',0)
 for tag,records,ls in [('wide',t['records'],l['steps']),('oam',ot['records'],ol['steps'])]:
  for rec in records:
   if rec['arm_clock']<=s['clock']<(rec['end_clock'] or steps[-1]['end_clock']):label=('interrupt' if ls[i]['owner']==2 else tag,rec['call_index'])
 labels.append(label)
last={};inputs=collections.defaultdict(set);exports=collections.defaultdict(set);nextuses=collections.defaultdict(set);needed_refresh=collections.defaultdict(set);changed_refresh=collections.defaultdict(set);entry=collections.defaultdict(dict);lastvalue={};lastcandidatevalue={};dmas=collections.defaultdict(list);first_start=t['records'][0]['arm_clock'];witnessedlive=set();code=collections.Counter();codetime=collections.Counter()
assert {d['step'] for d in l['dma']}=={i for i,z in enumerate(steps) if z['dma_cycles']}
unit_offsets=[[0],[0,1],[0,0],[0,0,1,1],[0,1,2,3],[0,1,0,1],[0,0],[0,0,1,1]]
for d in l['dma']:
 assert not d['control']&128 and all((d['b_addr']+off)&255!=128 for off in unit_offsets[d['control']&7])
 dmas[d['after_event_count']].append(d)
job_ends={r['call_index']:r['end_clock'] for r in ot['records'] if r['complete']}
def consume(ad,consumer):
 src=last.get(ad)
 if src and src['tag'] in ('wide','oam') and (consumer[1]!=src['job'] or consumer[0] not in ('wide','oam')):
  if src['job'] in job_ends:assert steps[i]['clock']>=job_ends[src['job']], 'external consumer before complete combined job'
  exports[f"job{src['job']}:{consumer[0]}"].add(ad)
for ordinal,e in enumerate(events,1):
 i=e['step'];tag,job=labels[i];ad=canon(e['addr']);st=steps[i]
 if ((e['addr']>>16)&127)<64:assert e['addr']&65535!=0x2180
 if ad is not None:
  if e['write']:
   last[ad]={'tag':tag,'job':job,'step':i,'value':e['value']};lastvalue[ad]=e['value']
   if tag in ('wide','oam'):lastcandidatevalue[ad]=(job,e['value'])
  else:
   src=last.get(ad)
   if tag in ('wide','oam') and e['kind']==0 and not(src and src['job']==job and src['tag'] in ('wide','oam')):
    inputs[f'job{job}'].add(ad)
    if job==2:
     if src and src['tag'] in ('wide','oam'):nextuses['previous_candidate_version'].add(ad)
     elif src and steps[src['step']]['clock']>=first_start:
      needed_refresh[src['tag']].add(ad)
      old=lastcandidatevalue.get(ad)
      if old is None or old[1]!=e['value']:changed_refresh[src['tag']].add(ad)
     else:nextuses['anchor_or_earlier_outside_version'].add(ad)
   consume(ad,(tag,job))
 for d in dmas[ordinal]:
  inc=0 if d['control']&8 else(-1 if d['control']&16 else 1)
  for n in range(d['bytes']):
   ad=canon((d['source']&0xff0000)|((d['source']+n*inc)&65535))
   if ad is not None:consume(ad,('DMA_'+format(0x2100+d['b_addr'],'04x'),0))
for i,s in enumerate(steps):
 if labels[i][0] not in ('wide','oam'):continue
 pc=(s['regs']['pbr']<<16)|s['regs']['pc'];page=pc&0xffff00
 code[page]+=1;codetime[page]+=s['end_clock']-s['clock']-s['dma_cycles']
result={'schema_version':1,'frames_requested':6,'actual_steps':len(steps),'actual_cpu_events':len(events),'complete_wide_calls':sum(r['complete'] for r in t['records']),'complete_oam_calls':sum(r['complete'] for r in ot['records']),'next_wide_call_partial':not t['records'][-1]['complete'],'repeat_equal':a==repeat,'same_final_state_wide_oam':t['final_serialized_machine_sha256']==ot['final_serialized_machine_sha256'],'final_serialized_state_sha256':t['final_serialized_machine_sha256'],'inputs':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in inputs.items()},'exports':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in exports.items()},'second_job_input_sources':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in nextuses.items()},'second_job_refresh_from_post_first_entry_outside_writes':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in needed_refresh.items()},'second_job_refresh_not_equal_to_last_candidate_write_or_unseen':{k:{'bytes':len(v),'ranges':ranges(v)} for k,v in changed_refresh.items()},'hot_code_pages':[{'start':f'{p:06x}','steps':n,'original_cpu_master_cycles':codetime[p]} for p,n in code.most_common(10)],'scope':'two complete combined jobs followed by partial third; samples only, not universal ownership'}
t['candidate_access_observation']['private_live_contract']=None;result['all_report_fields_match_trace_off']=a==off
(R/'evidence/residency-analysis.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
