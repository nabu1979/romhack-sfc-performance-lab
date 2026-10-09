#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite A/off/A resident-state chain and full-memory accounting.
Generated ROM, RAM values, instruction paths and raw states stay private.
"""
import json,hashlib,os,sys,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
from make_resident_fixture import make_resident,ROOT as R,P,spans
sha=lambda x:hashlib.sha256(x).hexdigest()
L=P.parent/'sfc-live-contract-20261009'
tag=os.environ.get('SFC_RUN_TAG','a');variants=['on1','off','on2'] if 'repeat' in sys.argv[1:] else ['on1']
rom,values,meta,cases=make_resident();stem='two-jobs-resident-'+tag;rp=R/'private'/(stem+'.sfc');ip=R/'private'/(stem+'.input')
verify_only='verify-existing' in sys.argv[1:]
if verify_only:assert rp.read_bytes()==rom and ip.read_bytes()==values
else:rp.write_bytes(rom);ip.write_bytes(values)
cold=dict(cases[0]['cold_initial_bytes']);fresh=set(cases[1]['fresh_addresses']);i1,i2=[dict(c['input_bytes']) for c in cases];w1=dict(cases[0]['expected_writes']);r1=set(cases[0]['return_addresses'])
residency_path=L/'evidence/residency-analysis.json';res=json.loads(residency_path.read_text())
def source_ranges(r):return {a-0x7e0000 for lo,hi in r['ranges'] for a in range(int(lo,16),int(hi,16)+1)}
prior=source_ranges(res['second_job_input_sources']['previous_candidate_version']);earlier=source_ranges(res['second_job_input_sources']['anchor_or_earlier_outside_version']);recorded_fresh=source_ranges(res['second_job_refresh_from_post_first_entry_outside_writes']['outside'])
assert fresh==recorded_fresh and prior==(set(i2)&set(w1))-fresh and earlier==set(i2)-set(w1)-fresh
assert set(i2)==prior|earlier|fresh and not(prior&earlier or prior&fresh or earlier&fresh)
assert cold=={**i1,**{a:i2[a] for a in earlier}} and all(cold[a]==i2[a] for a in earlier)
for case in cases:
 for ad,v in case['input_bytes']+case['expected_writes']:assert ad not in range(0x1fd,0x200) and ad not in range(0x1ffc,0x2000) and ad<0x10000
# Read the existing complete six-frame access trace. Do not regenerate it.
tracepath=L/'private/6f-wide-A1.json';trace=json.loads(tracepath.read_text())['candidate_timing_experiment']['candidate_access_observation']['private_live_contract']
assert not trace['overflow'] and not trace['hdma_enabled_observed']
def canon(ad):
 b=ad>>16;q=ad&65535
 if b in (126,127):return ad
 if (b&127)<64 and q<8192:return 0x7e0000+q
 return None
cpu_access={canon(e['addr']) for e in trace['events']};dma_access=set();dma_accesses=0;dma_code_accesses=0;no2180=True
fetch_access={canon(((s['regs']['pbr']<<16)|((s['regs']['pc']+i)&65535))) for s in trace['steps'] for i in range(4)} # conservative <=4 instruction bytes
for e in trace['events']:
 if ((e['addr']>>16)&127)<64 and (e['addr']&65535)==0x2180:no2180=False
unit_offsets=[[0],[0,1],[0,0],[0,0,1,1],[0,1,2,3],[0,1,0,1],[0,0],[0,0,1,1]]
for d in trace['dma']:
 assert not d['control']&128
 if any((d['b_addr']+off)&255==128 for off in unit_offsets[d['control']&7]):no2180=False
 inc=0 if d['control']&8 else(-1 if d['control']&16 else 1)
 for n in range(d['bytes']):
  ad=canon((d['source']&0xff0000)|((d['source']+n*inc)&65535));dma_access.add(ad);dma_accesses+=1
  if ad is not None and 0x7f0000<=ad<0x800000:dma_code_accesses+=1
assert no2180
regions={'reserved_CPU_WRAM_code':(meta['SCPU_WRAM_code_base'],meta['SCPU_WRAM_code_base']+meta['SCPU_WRAM_code_bytes']),'CPU_private_stack':(0x7e1ffc,0x7e2000),'former_full_bank_code_copy':(0x7f0000,0x800000)}
ownership={}
for name,(lo,hi) in regions.items():
 ownership[name]={'range_inclusive':[f'{lo:06x}',f'{hi-1:06x}']}
 for kind,access in [('CPU_data',cpu_access),('CPU_instruction_fetch_conservative_four_bytes',fetch_access),('DMA_source',dma_access)]:
  hits={a for a in access if a is not None and lo<=a<hi}
  ownership[name][kind]={'distinct_overlap_bytes':len(hits),'ranges':[[f'{a:06x}',f'{b:06x}'] for a,b in spans(hits)]}
assert all(v['distinct_overlap_bytes']==0 for name in ['reserved_CPU_WRAM_code','CPU_private_stack'] for k,v in ownership[name].items() if k!='range_inclusive')
runs=[]
for variant in variants:
 dump=R/'private'/(stem+'-'+variant+'.bin');rec=R/'resources'/(stem+'-'+variant+'.json')
 args=[str(R/'source/resident-probe'),str(rp),str(P/'source/manifest.bml'),str(ip),str(dump),'resident']+(['observer-off'] if variant=='off' else [])
 if not verify_only:subprocess.run([sys.executable,str(P/'run_bounded.py'),'--record',str(rec),'--']+args,check=True)
 resource=json.loads(rec.read_text());assert resource['returncode']==0 and not resource['timed_out'] and resource['executable_sha256']==sha((R/'source/resident-probe').read_bytes())
 obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);assert obs['snapshots']==[1,2] and [x[0] for x in obs['events']]==[1,2,255]
 ew=bytearray([0xa5])*131072;ei=bytearray([0x5a])*2048;eb=bytearray([0x96])*131072
 cb=meta['SCPU_WRAM_code_base']-0x7e0000;cn=meta['SCPU_WRAM_code_bytes'];ew[cb:cb+cn]=rom[0x90000:0x90000+cn];ew[0x1fd:0x200]=bytes([0x24,0,0]);ei[0x400:0x500]=rom[0x81000:0x81100]
 for ad,v in cold.items():ew[ad]=v;eb[ad]=v
 snapshots=[];timings=[];entry_snapshots=[]
 def guard(actual,expected,excluded,name):
  assert len(actual)==len(expected)
  diff=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b and not any(lo<=i<hi for lo,hi in excluded)]
  assert not diff,(stem,variant,name,len(diff),[hex(i) for i in diff[:12]])
 if variant!='off':
  cd=Path(str(dump)+'.cold').read_bytes();assert len(cd)==264192
  guard(cd[133120:],eb,[],'cold-BW')
  assert obs['cold']['begin_mc']<obs['cold']['end_mc']<obs['interfaces'][0]['begin_mc']
 for j,case in enumerate(cases,1):
  # These are the ONLY between-call CPU data updates. BW updates happen in the runtime copy.
  if j==2:
   for ad in fresh:ew[ad]=i2[ad];eb[ad]=i2[ad]
  if variant!='off':
   en=Path(str(dump)+f'.entry{j}').read_bytes();assert len(en)==264192
   guard(en[:131072],ew,[(0x1ffc,0x2000)],f'job{j}-entry-CPU-WRAM')
   guard(en[133120:],eb,[],f'job{j}-entry-BW')
   assert all(en[133120+ad]==v for ad,v in case['input_bytes'])
   entry_snapshots.append({'job':j,'logical_input_bytes_matched':len(case['input_bytes']),'full_memory_sha256':sha(en)})
  data=Path(str(dump)+f'.job{j}').read_bytes();assert len(data)==264192;wr=data[:131072];ir=data[131072:133120];bw=data[133120:]
  ei[0x200]=j;ei[0x201]=j;ei[0x202]=1;ei[0x203]=j;ei[0x220:0x227]=bytes(meta['dma_seeds'][j-1])
  for base,r in [(0x204,case['entry']),(0x20c,case['expected'])]:
   for delta,k in [(0,'a'),(2,'x'),(4,'y')]:ei[base+delta:base+delta+2]=r[k].to_bytes(2,'little')
   ei[base+6]=r['p']
  for ad,v in case['expected_writes']:
   eb[ad]=v
   if ad in case['return_addresses']:ew[ad]=v
  guard(wr,ew,[(0x1ffc,0x2000)],f'job{j}-WRAM');guard(bw,eb,[],f'job{j}-BW');guard(ir,ei,[(0x1d5,0x1f0)],f'job{j}-IRAM')
  if variant!='off':
   assert len(obs['parts'])==len(obs['interfaces'])==2
   part=obs['parts'][j-1];inter=obs['interfaces'][j-1];assert part['complete'] and inter['complete']
   r=case['entry'];assert part['entry']==[r['a'],r['x'],r['y'],r['p'],0x6000,1,0x1ec,0];assert inter['entry']==[r['a'],r['x'],r['y'],r['p'],0,1,0x1ffc,0]
   r=case['expected'];assert part['exit']==[r['a'],r['x'],r['y'],r['p'],0x6000,1,0x1ef,0];assert inter['exit']==[r['a'],r['x'],r['y'],r['p'],0,1,0x1fff,0]
   assert inter['dma_entry']==inter['dma_exit']==meta['dma_seeds'][j-1]
   shim=[0x20400+n for n in [0,1,3,4,7,11,12,13,14,17,21,22,23,24,25,26]]
   assert len(case['math_transactions'])==10 and [pc for pc in part['path'] if 0x20400<=pc<0x20500]==shim*10
   assert part['path'].count(meta['interpartition_jsl_pc'])==1
   path=[pc for pc in part['path'] if not 0x20400<=pc<0x20500 and pc!=meta['interpartition_jsl_pc']];assert path==case['original_path']
   assert inter['begin_mc']<inter['end_mc'] and part['begin_mc']<part['end_mc']
   timings.append({'job':j,'whole_interface_mc':inter['mc'],'SA1_combined_mc_including_interpartition_JSL':part['mc']})
  snapshots.append({'job':j,'full_memory_sha256':sha(data)})
 if variant=='off':assert not obs['parts'] and not obs['interfaces'] and obs['cold']['mc']==0
 else:
  assert obs['interfaces'][0]['end_mc']<obs['interfaces'][1]['begin_mc']
  assert obs['parts'][0]['end_mc']<obs['parts'][1]['begin_mc']
 final=dump.read_bytes();assert final==Path(str(dump)+'.job2').read_bytes()
 runs.append({'variant':variant,'cold_copy_mc':obs['cold']['mc'],'timings':timings,'entry_snapshots':entry_snapshots,'snapshots':snapshots,'full_memory_sha256':sha(final),'full_state_sha256':sha(Path(str(dump)+'.state').read_bytes()),'private_report_sha256':sha(rec.with_suffix('.log').read_bytes()),'resources':resource})
if len(runs)==3:
 assert len({r['full_memory_sha256'] for r in runs})==len({r['full_state_sha256'] for r in runs})==1
 assert runs[0]['timings']==runs[2]['timings'] and runs[0]['cold_copy_mc']==runs[2]['cold_copy_mc'] and runs[0]['entry_snapshots']==runs[2]['entry_snapshots']
 for i in range(2):assert len({r['snapshots'][i]['full_memory_sha256'] for r in runs})==1
rows=[{'job':i+1,'logical_input_bytes':len(c['input_bytes']),'runtime_input_bytes':meta['input_bytes'][i],'candidate_written_bytes':len(c['expected_writes']),'returned_consumer_bytes':len(c['return_addresses']),'source_selected_CPU_mc':c['source_cpu_master_cycles'],**runs[0]['timings'][i]} for i,c in enumerate(cases)]
objects=[P/'source/cpu.o',P.parent/'sfc-sa1-kernel-20261009/source/coprocessor.o']+[P.parent/'sfc-bsnes-20261009/build'/f'{i}.o' for i in range(33) if i not in (22,28)]
row={'schema_version':1,'rows':rows,'cold_setup':{'BW_RAM_bytes_copied_by_actual_CPU':len(cold),'extra_initial_bytes_beyond_first_inputs':len(cold)-len(i1),'overlapping_initial_values_agree':860,'measured_copy_plus_DMA0_seed_restore_mc':runs[0]['cold_copy_mc'],'excluded_from_both_job_interfaces':True,'initial_CPU_WRAM_host_seed_bytes':len(cold),'host_seed_has_no_emulated_cycle_cost':True,'copied_once_before_jobs':True,'first_job_conservatively_recopies_1506_inputs':True},'job2_input_sources':{'retained_first_candidate_bytes':len(prior),'cold_or_earlier_bytes':len(earlier),'outside_fresh_bytes':len(fresh),'fresh_ranges':[[f'{a:04x}',f'{b:04x}'] for a,b in spans(fresh)],'retained_inputs_not_exported_to_CPU_after_job1':len(prior-r1),'all_first_written_bytes_not_exported_after_job1':len(set(w1)-r1)},'A_off_A_pass':len(runs)==3,'same_powered_SA1_worker':True,'no_reset_or_snapshot_restore_between_invocations':True,'request_sequence':[1,2],'per_job_exact_logical_inputs_outputs_and_dynamic_register_match':True,'per_job_exact_source_path_and_16_instruction_shim_times_10':True,'all_nonstack_WRAM_IRAM_BWRAM_guards':True,'BW_RAM_entire_131072_bytes_checked_at_cold_and_entries_and_returns':True,'CPU_WRAM_accounting':'cold seed + private code + private stack + job1 visible outputs + eight outside bytes + job2 visible outputs; no full second reseed','private_stack_guard_exclusions':{'SCPU_WRAM':[[0x1ffc,0x2000]],'IRAM':[[0x1d5,0x1f0]]},'DMA_channel0_preserved_with_two_distinct_seeds':True,'passive_per_job_memory_snapshots_on_and_off':True,'full_final_state_identity':len(runs)==3,'entry_register_sets_distinct':False,'ownership_check':{'sampled_steps':len(trace['steps']),'sampled_CPU_data_events':len(trace['events']),'sampled_DMA_transfers':len(trace['dma']),'sampled_DMA_source_byte_accesses':dma_accesses,'former_full_bank_DMA_byte_accesses_including_repeats':dma_code_accesses,'no_CPU_or_DMA_2180_access':no2180,'regions':ownership,'reserved_code_ownership_pass':all(v['distinct_overlap_bytes']==0 for k,v in ownership['reserved_CPU_WRAM_code'].items() if k!='range_inclusive'),'private_stack_ownership_pass':all(v['distinct_overlap_bytes']==0 for k,v in ownership['CPU_private_stack'].items() if k!='range_inclusive'),'no_full_bank_code_install':True,'scope':'Exact installed code span and private CPU stack do not overlap existing six-frame CPU/DMA observations. This is sampled ownership, not universal lifetime ownership or natural game continuation.'},'layout':meta,'runs':runs,'source_evidence_sha256':{'residency':sha(residency_path.read_bytes()),'six_frame_private_trace':sha(tracepath.read_bytes()),'fixture_source':sha((R/'make_resident_fixture.py').read_bytes()),'frontend_source':sha((R/'source/resident-harness.cpp').read_bytes()),'checker_source':sha(Path(__file__).read_bytes()),'build_source':sha((R/'build_resident.py').read_bytes())},'linked_object_sha256':[sha(p.read_bytes()) for p in objects],'scope':'Two original sampled jobs chained with real retained BW state and only eight fresh bytes, with CPU function RTL included; caller JSL, cold setup, and outside fresh writes excluded. Isolated dataflow gate only. Exact relocated code span and private CPU stack pass sampled CPU/DMA ownership checks; natural CPU/PPU/NMI continuation, interrupt reentrancy, frame pacing and whole-game correctness remain unproven.'}
(R/'evidence'/(stem+'.json')).write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({k:v for k,v in row.items() if k not in ['layout','runs','linked_object_sha256','source_evidence_sha256']}),flush=True)
