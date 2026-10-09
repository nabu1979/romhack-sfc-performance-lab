#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded private extraction; does not execute game instructions or infer replay equivalence."""
import collections, hashlib, json
from pathlib import Path
R=Path(__file__).resolve().parent
L=R.parent.parent/'sfc-live-contract-20261009/private'

def dump(path,doc):
 path.write_text(json.dumps(doc,separators=(',',':'))+'\n')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def canon(ad):
 b=ad>>16;o=ad&65535
 if b in (126,127):return ad-0x7e0000
 if (b&127)<64 and o<8192:return o
 return None
def space(ad):
 if canon(ad) is not None:return 'wram'
 b=ad>>16;o=ad&65535
 if (b&127)<64 and 0x2000<=o<0x6000:return 'system_mmio_or_unmapped'
 return 'cartridge_or_unmapped'
def pc(s):return s['regs']['pbr']*65536+s['regs']['pc']
def event_copy(e,steps):return {**e,'pc':pc(steps[e['step']]),'owner':steps[e['step']]['owner'],'space':space(e['addr']),'canonical_wram_offset':canon(e['addr'])}
def rows(d):return sorted(d.items())
def contract(doc,label,record):
 t=doc['candidate_timing_experiment'];live=t['candidate_access_observation']['private_live_contract'];ss=live['steps'];ee=live['events'];ci=record['call_index']
 indices=[i for i,s in enumerate(ss) if s['owner'] in (1,2) and s['call_index']==ci];a=min(indices);b=max(indices)
 assert indices==list(range(a,b+1));assert record['complete'] and not record['failure']
 assert a>0 and b+1<len(ss)
 first=ss[a];last=ss[b];after=ss[b+1];caller=ss[a-1]
 assert first['owner']==last['owner']==1 and caller['opcode']==0x22 and caller['regs']['pc']==record['caller_pc']
 assert first['regs']['pc']==record['entry_pc'] and first['regs']['s']==record['entry_sp'] and not first['regs']['e']
 assert last['opcode']==0x6b and after['regs']['pc']==record['return_pc'] and after['regs']['s']==record['caller_sp']
 assert first['regs']['s']+3==after['regs']['s'] and first['clock']==record['begin_clock'] and last['end_clock']==record['end_clock']
 assert all(s['end_clock']==ss[i+1]['clock'] for i,s in enumerate(ss[a:b],start=a))
 selected=[event_copy(e,ss) for e in ee if a<=e['step']<=b]
 own=[e for e in selected if e['owner']==1];intr=[e for e in selected if e['owner']==2]
 data=[e for e in own if e['kind']==0];stack=[e for e in own if e['kind']==2]
 assert all(s['event']==0 and s['opcode'] is not None for s in ss[a:b+1] if s['owner']==1)
 assert set(e['kind'] for e in selected)<={0,2}
 cpu=sum(s['end_clock']-s['clock']-s['dma_cycles'] for s in ss[a:b+1] if s['owner']==1)
 icpu=sum(s['end_clock']-s['clock']-s['dma_cycles'] for s in ss[a:b+1] if s['owner']==2)
 dma=sum(s['dma_cycles'] for s in ss[a:b+1] if s['owner']==1)
 idma=sum(s['dma_cycles'] for s in ss[a:b+1] if s['owner']==2)
 assert cpu==record['candidate_cpu_master_cycles'] and icpu==record['interrupt_cpu_master_cycles']
 assert dma==record['candidate_dma_master_cycles'] and idma==record['interrupt_dma_master_cycles']
 assert cpu+icpu+dma+idma==record['end_clock']-record['begin_clock']
 inputs={};writes={};readset=set();writeset=set();seen=set();versions=collections.defaultdict(list);drift=[];stackinputs={};stackwrites={};stackseen=set()
 for e in data:
  ad=e['canonical_wram_offset']
  if ad is None:continue
  if e['write']:
   writes[ad]=e['value'];seen.add(ad);writeset.add(ad)
  else:
   readset.add(ad)
   if ad not in seen:
    inputs.setdefault(ad,e['value'])
    if not versions[ad] or versions[ad][-1]['value']!=e['value']:versions[ad].append({'step':e['step'],'value':e['value']})
   elif writes[ad]!=e['value']:drift.append({'addr':ad,'step':e['step'],'candidate_last_write_value':writes[ad],'read_value':e['value']})
 for e in stack:
  ad=e['canonical_wram_offset'];assert ad is not None
  if e['write']:stackwrites[ad]=e['value'];stackseen.add(ad)
  elif ad not in stackseen:
   if ad in stackinputs:assert stackinputs[ad]==e['value']
   stackinputs[ad]=e['value']
 expected_return_addresses=set(range(first['regs']['s']+1,first['regs']['s']+4))
 stack_only_return=set(stackinputs)==expected_return_addresses
 returned_pc=(stackinputs.get(first['regs']['s']+1,0)|stackinputs.get(first['regs']['s']+2,0)<<8)+1
 returned_bank=stackinputs.get(first['regs']['s']+3)
 return_bytes_valid=stack_only_return and (returned_pc&65535)==after['regs']['pc'] and returned_bank==after['regs']['pbr']
 stack_set={e['canonical_wram_offset'] for e in selected if e['kind']==2}
 aliases=(readset|writeset)&stack_set
 # Every observed dispatch, including nested dispatches, must match its post-RTI register image.
 irq_stack=[];interrupts=[]
 for i in range(a,b+1):
  s=ss[i]
  if s['owner']!=2:assert not irq_stack;continue
  if s['event'] in (1,2):irq_stack.append((i,s))
  if s['opcode']==0x40:
   assert irq_stack
   start,z=irq_stack.pop();resume=ss[i+1]
   diff=[k for k in z['regs'] if z['regs'][k]!=resume['regs'][k]]
   iev=[e for e in intr if start<=e['step']<=i]
   iw={e['canonical_wram_offset'] for e in iev if e['write'] and e['canonical_wram_offset'] is not None}
   idw={e['canonical_wram_offset'] for e in iev if e['write'] and e['kind']==0 and e['canonical_wram_offset'] is not None}
   interrupts.append({'entry_step':start,'return_step':i,'resume_step':i+1,'event':z['event'],'entry':z['regs'],'resume':resume['regs'],'register_differences':diff,'all_registers_preserved':not diff,'cpu_master_cycles':sum(x['end_clock']-x['clock']-x['dma_cycles'] for x in ss[start:i+1]),'wram_write_offsets':sorted(iw),'data_write_offsets':sorted(idw),'candidate_data_intersections':sorted(iw&(readset|writeset))})
 assert not irq_stack and len(interrupts)==record['interrupt_dispatches']==record['matched_interrupt_returns']
 # For each interrupt WRAM write, find the next candidate data access. A read before overwrite is an actual dependency.
 next_access={};interrupt_consumption=[]
 for e in reversed(selected):
  ad=e['canonical_wram_offset']
  if ad is None:continue
  if e['owner']==1 and e['kind']==0:next_access[ad]=e
  elif e['owner']==2 and e['write']:
   n=next_access.get(ad)
   if n and not n['write']:interrupt_consumption.append({'interrupt_write':e,'next_candidate_read':n,'same_value':n['value']==e['value']})
 external=[e for e in data if e['space']!='wram']
 rom=[e for e in external if e['space']=='cartridge_or_unmapped']
 sys=[e for e in external if e['space']=='system_mmio_or_unmapped']
 math_writes=[e for e in sys if e['write'] and (e['addr']&65535) in (0x4202,0x4203)]
 math_transactions=[];pending=None
 for e in math_writes:
  if (e['addr']&65535)==0x4202:
   assert pending is None;pending=e
  else:
   assert pending is not None
   sr=ss[e['step']]['regs'];reads=[x for x in sys if not x['write'] and x['step']>=e['step'] and (x['addr']&65535) in (0x4216,0x4217)]
   math_transactions.append({'operand_low':pending,'operand_high':e,'same_instruction':pending['step']==e['step'],'site':pc(ss[e['step']]),'opcode':ss[e['step']]['opcode'],'registers':sr,'native_mx16_dbr1':not sr['e'] and not(sr['p']&0x30) and sr['dbr']==1,'next_product_reads':reads[:2]});pending=None
 assert pending is None
 case={'schema_version':2,'case_id':f'job{ci}-{label}','name':f'job{ci}-{label}','index':(ci-1)*2+(1 if label=='oam' else 0),'job':ci,'call_index':ci,'partition':label,'entry':first['regs'],'expected':after['regs'],'native_entry_step':a,'native_return_step':b,'expected_registers_step':b+1,'caller_step':a-1,'first_clock':first['clock'],'after_clock':after['clock'],'input_bytes':rows(inputs),'expected_writes':rows(writes),'original_path':[pc(s) for s in ss[a:b+1] if s['owner']==1],'original_instruction_sequence':[{'step':i,'pc':pc(s),'opcode':s['opcode']} for i,s in enumerate(ss[a:b+1],start=a) if s['owner']==1],'original_kernel_cpu_mc':cpu,'original_cpu_mc':cpu,'source_cpu_master_cycles':cpu,'excluded_interrupt_mc':icpu,'excluded_dma_mc':dma+idma,'candidate_events':own,'interrupt_events':intr,'interrupts':interrupts,'stack_input_bytes':rows(stackinputs),'stack_expected_writes':rows(stackwrites),'stack_input_is_only_three_caller_return_bytes':stack_only_return,'caller_return_bytes_decode_correctly':return_bytes_valid,'data_stack_alias_offsets':sorted(aliases),'read_before_local_write_versions':{str(k):v for k,v in versions.items() if len(v)>1},'post_local_write_read_drift':drift,'interrupt_write_consumption':interrupt_consumption,'external_data_events':external,'system_mmio_or_unmapped_events':sys,'cartridge_or_unmapped_data_events':rom,'math_transactions':math_transactions,'unobserved_external_dependencies':{'instruction_operand_bytes':'Not recorded; source cartridge required to reconstruct or relocate instructions. Observed PC/opcode path does not encode operands.','mmio_semantics':'Observed byte values do not prove equivalent behavior on SA-1; arithmetic operations need an explicit replacement contract.','cartridge_mapping':'Data events classed cartridge-or-unmapped are not assumed ROM without a separate mapping/source audit.'},'claim':'Observed native per-call contract only; no completion equivalence or SA-1 correctness inferred.'}
 summary={'case_id':case['case_id'],'candidate_instructions':len(case['original_path']),'source_cpu_master_cycles':cpu,'excluded_interrupt_mc':icpu,'excluded_dma_mc':dma+idma,'input_unique_bytes':len(inputs),'output_unique_bytes':len(writes),'data_read_unique_bytes':len(readset),'stack_input_unique_bytes':len(stackinputs),'stack_input_is_only_three_caller_return_bytes':stack_only_return,'caller_return_bytes_decode_correctly':return_bytes_valid,'game_data_stack_alias_bytes':len(aliases),'interrupt_count':len(interrupts),'all_interrupt_registers_preserved':all(x['all_registers_preserved'] for x in interrupts),'interrupt_candidate_data_intersection_bytes':len(set().union(*(set(x['candidate_data_intersections']) for x in interrupts))) if interrupts else 0,'interrupt_writes_consumed_before_candidate_overwrite':len(interrupt_consumption),'read_before_local_write_nonstationary_bytes':sum(len(v)>1 for v in versions.values()),'post_local_write_read_drift_events':len(drift),'cartridge_or_unmapped_reads':sum(not e['write'] for e in rom),'cartridge_or_unmapped_read_unique_addresses':len({e['addr'] for e in rom if not e['write']}),'cartridge_or_unmapped_writes':sum(e['write'] for e in rom),'system_reads':sum(not e['write'] for e in sys),'system_writes':sum(e['write'] for e in sys),'math_transactions':len(math_transactions),'all_math_native_mx16_dbr1':all(x['native_mx16_dbr1'] for x in math_transactions),'native_entry_return_checked':True,'completion_equivalence_proven':False}
 return case,summary

def combine(w,o,source):
 # Same source trace timeline and adjacent validated calls; omit only the intervening JSL from partition CPU sum.
 ss=source['candidate_timing_experiment']['candidate_access_observation']['private_live_contract']['steps']
 assert w['native_return_step']+2==o['native_entry_step']
 bridge=ss[w['native_return_step']+1]
 assert bridge['opcode']==0x22 and bridge['clock']==w['after_clock'] and bridge['end_clock']==o['first_clock']
 inp={};out={};versions=collections.defaultdict(list);drift=[]
 events=w['candidate_events']+o['candidate_events']
 for e in events:
  ad=e['canonical_wram_offset']
  if e['kind']!=0 or ad is None:continue
  if e['write']:out[ad]=e['value']
  elif ad not in out:
   inp.setdefault(ad,e['value'])
   if not versions[ad] or versions[ad][-1]['value']!=e['value']:versions[ad].append({'step':e['step'],'value':e['value']})
  elif out[ad]!=e['value']:drift.append({'addr':ad,'step':e['step'],'candidate_last_write_value':out[ad],'read_value':e['value']})
 forwarding=set(dict(w['expected_writes']))&set(dict(o['input_bytes']))
 mismatch=[ad for ad in forwarding if dict(w['expected_writes'])[ad]!=dict(o['input_bytes'])[ad]]
 assert not mismatch
 c={'schema_version':2,'case_id':f'job{w["call_index"]}-combined','partition_cases':[w['case_id'],o['case_id']],'entry':w['entry'],'expected':o['expected'],'input_bytes':rows(inp),'expected_writes':rows(out),'forwarded_wide_outputs_to_oam_inputs':sorted(forwarding),'forwarding_value_mismatch_offsets':mismatch,'source_cpu_master_cycles':w['source_cpu_master_cycles']+o['source_cpu_master_cycles'],'excluded_interpartition_jsl_mc':bridge['end_clock']-bridge['clock']-bridge['dma_cycles'],'excluded_interrupt_mc':w['excluded_interrupt_mc']+o['excluded_interrupt_mc'],'excluded_dma_mc':w['excluded_dma_mc']+o['excluded_dma_mc'],'read_before_local_write_versions':{str(k):v for k,v in versions.items() if len(v)>1},'post_local_write_read_drift':drift,'input_semantics':'First candidate data read before either partition has written the canonical WRAM byte, across the sequential pair. Interpartition JSL affects stack only.','claim':'Logical sequential pair contract; not a new native single-call stack or return ABI, and not completion equivalence.'}
 s={'case_id':c['case_id'],'input_unique_bytes':len(inp),'output_unique_bytes':len(out),'forwarded_unique_bytes':len(forwarding),'forwarding_value_mismatches':len(mismatch),'source_cpu_master_cycles':c['source_cpu_master_cycles'],'excluded_interpartition_jsl_mc':c['excluded_interpartition_jsl_mc'],'excluded_interrupt_mc':c['excluded_interrupt_mc'],'excluded_dma_mc':c['excluded_dma_mc'],'read_before_local_write_nonstationary_bytes':sum(len(v)>1 for v in versions.values()),'post_local_write_read_drift_events':len(drift),'completion_equivalence_proven':False}
 return c,s

def main():
 docs={};cases={};summaries=[];sources=[];exclusions=[]
 for label in ('wide','oam'):
  p=L/f'6f-{label}-A1.json';doc=json.loads(p.read_text());docs[label]=doc;t=doc['candidate_timing_experiment'];live=t['candidate_access_observation']['private_live_contract']
  assert not live['overflow'] and live['cpu_only'] and not live['hdma_enabled_observed']
  assert not t['failure'] and t['requested_inside_divisor']==t['outside_divisor']==1
  sources.append({'partition':label,'sha256':sha(p),'source_filename':p.name,'full_trace_steps':len(live['steps']),'full_trace_events':len(live['events']),'instruction_operand_bytes_recorded':False})
  for rec in t['records']:
   if not rec['complete']:
    exclusions.append({'partition':label,'call_index':rec['call_index'],'reason':rec['partial_reason']});continue
   case,summary=contract(doc,label,rec);cases[case['case_id']]=case;path=R/'private'/f'{case["case_id"]}.json';dump(path,case);summary['private_contract_sha256']=sha(path);summaries.append(summary)
 assert len(cases)==4
 dump(R/'private/partition-cases.json',sorted(cases.values(),key=lambda c:c['index']))
 # Observation ownership differs; every other machine step, byte event, and DMA observation agrees.
 wl=docs['wide']['candidate_timing_experiment']['candidate_access_observation']['private_live_contract'];ol=docs['oam']['candidate_timing_experiment']['candidate_access_observation']['private_live_contract']
 assert len(wl['steps'])==len(ol['steps'])
 for w,o in zip(wl['steps'],ol['steps']):assert {k:v for k,v in w.items() if k not in ('owner','call_index')}=={k:v for k,v in o.items() if k not in ('owner','call_index')}
 assert wl['events']==ol['events'] and wl['dma']==ol['dma'] and wl['final_regs']==ol['final_regs']
 combined=[]
 for i in (1,2):
  c,s=combine(cases[f'job{i}-wide'],cases[f'job{i}-oam'],docs['wide']);p=R/'private'/f'{c["case_id"]}.json';dump(p,c);s['private_contract_sha256']=sha(p);combined.append(s)
 manifest={'schema_version':2,'game':'Gradius III','scope':'Two observed complete sequential wide/OAM jobs; four isolated contracts and two logical pair contracts. Values, registers, instructions, paths and byte events are private.','sources':sources,'cross_source_identical_machine_steps_and_byte_events':True,'cases':summaries,'combined_cases':combined,'excluded_partial_calls':exclusions,'source_cycle_semantics':'Native owner-1 instruction end-clock minus start-clock minus DMA cycles, including final RTL, excluding caller JSL, interrupt dispatch/handler/RTI and all DMA. Logical pair also excludes the intervening caller JSL.','limitations':['Observed contracts only. No SA-1 completion equivalence or speedup conclusion.','Instruction operands were not captured; relocation needs source cartridge and mapping audit.','Cartridge-or-unmapped data reads are retained privately without assuming ROM.','Arithmetic MMIO values and transaction ordering are retained privately; SA-1 needs a separately validated replacement.'],'rom_bytes_published':False,'data_values_published':False}
 (R/'evidence/case-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
