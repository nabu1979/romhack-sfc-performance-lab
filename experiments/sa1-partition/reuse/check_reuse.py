#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A/off/A, two distinct sampled jobs on one powered worker; no game continuation claim."""
import json,hashlib,os,sys,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
from make_reuse_fixture import make_reuse,ROOT as R,P
sha=lambda x:hashlib.sha256(x).hexdigest()
tag=os.environ.get('SFC_RUN_TAG','a');variants=['on1','off','on2'] if 'repeat' in sys.argv[1:] else ['on1']
rom,values,meta,cases=make_reuse();stem='two-jobs-reuse-'+tag;rp=R/'private'/(stem+'.sfc');ip=R/'private'/(stem+'.input')
verify_only='verify-existing' in sys.argv[1:]
if verify_only:assert rp.read_bytes()==rom and ip.read_bytes()==values
else:rp.write_bytes(rom);ip.write_bytes(values)
for case in cases:
 for ad,v in case['input_bytes']+case['expected_writes']:assert ad not in range(0x1fd,0x200) and ad not in range(0x1ffc,0x2000) and ad<0x10000
runs=[]
for variant in variants:
 dump=R/'private'/(stem+'-'+variant+'.bin');rec=R/'resources'/(stem+'-'+variant+'.json')
 args=[str(R/'source/reuse-probe'),str(rp),str(P/'source/manifest.bml'),str(ip),str(dump),'reuse']+(['observer-off'] if variant=='off' else [])
 if not verify_only:subprocess.run([sys.executable,str(P/'run_bounded.py'),'--record',str(rec),'--']+args,check=True)
 resource=json.loads(rec.read_text());assert resource['returncode']==0 and not resource['timed_out'] and resource['executable_sha256']==sha((R/'source/reuse-probe').read_bytes())
 obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);assert obs['snapshots']==[1,2] and [x[0] for x in obs['events']]==[1,2,255]
 ew=bytearray([0xa5])*131072;ei=bytearray([0x5a])*2048;eb=bytearray([0x96])*131072
 ew[0x10000:0x20000]=rom[0x90000:0xa0000];ew[0x1fd:0x200]=bytes([0x24,0,0]);ei[0x400:0x500]=rom[0x81000:0x81100]
 snapshots=[];timings=[]
 def guard(actual,expected,excluded,name):
  diff=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b and not any(lo<=i<hi for lo,hi in excluded)]
  assert not diff,(stem,variant,name,len(diff),[hex(i) for i in diff[:12]])
 for j,case in enumerate(cases,1):
  data=Path(str(dump)+f'.job{j}').read_bytes();assert len(data)==264192;wr=data[:131072];ir=data[131072:133120];bw=data[133120:]
  ei[0x200]=j;ei[0x201]=j;ei[0x202]=1;ei[0x203]=j;ei[0x220:0x227]=bytes(meta['dma_seeds'][j-1])
  for base,r in [(0x204,case['entry']),(0x20c,case['expected'])]:
   for delta,k in [(0,'a'),(2,'x'),(4,'y')]:ei[base+delta:base+delta+2]=r[k].to_bytes(2,'little')
   ei[base+6]=r['p']
  for ad,v in case['input_bytes']:ew[ad]=v;eb[ad]=v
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
   assert len(case['math_transactions'])==10
   assert [pc for pc in part['path'] if 0x20400<=pc<0x20500]==shim*10
   assert part['path'].count(meta['interpartition_jsl_pc'])==1
   path=[pc for pc in part['path'] if not 0x20400<=pc<0x20500 and pc!=meta['interpartition_jsl_pc']];assert path==case['original_path']
   assert inter['begin_mc']<inter['end_mc'] and part['begin_mc']<part['end_mc']
   timings.append({'job':j,'whole_interface_mc':inter['mc'],'SA1_combined_mc_including_interpartition_JSL':part['mc']})
  snapshots.append({'job':j,'full_memory_sha256':sha(data)})
 if variant=='off':assert not obs['parts'] and not obs['interfaces']
 else:
  assert obs['interfaces'][0]['end_mc']<obs['interfaces'][1]['begin_mc']
  assert obs['parts'][0]['end_mc']<obs['parts'][1]['begin_mc']
 final=dump.read_bytes();assert final==Path(str(dump)+'.job2').read_bytes()
 runs.append({'variant':variant,'timings':timings,'snapshots':snapshots,'full_memory_sha256':sha(final),'full_state_sha256':sha(Path(str(dump)+'.state').read_bytes()),'private_report_sha256':sha(rec.with_suffix('.log').read_bytes()),'resources':json.loads(rec.read_text())})
if len(runs)==3:
 assert len({r['full_memory_sha256'] for r in runs})==len({r['full_state_sha256'] for r in runs})==1
 assert runs[0]['timings']==runs[2]['timings']
 for i in range(2):assert len({r['snapshots'][i]['full_memory_sha256'] for r in runs})==1
rows=[{'job':i+1,'input_bytes':len(c['input_bytes']),'candidate_written_bytes':len(c['expected_writes']),'returned_consumer_bytes':len(c['return_addresses']),'source_selected_CPU_mc':c['source_cpu_master_cycles'],**runs[0]['timings'][i]} for i,c in enumerate(cases)]
# Report source/objects privately: their hashes establish exact linkage without publishing artifacts.
objects=[P/'source/cpu.o',P.parent/'sfc-sa1-kernel-20261009/source/coprocessor.o']+[P.parent/'sfc-bsnes-20261009/build'/f'{i}.o' for i in range(33) if i not in (22,28)]
row={'schema_version':1,'rows':rows,'A_off_A_pass':len(runs)==3,'same_powered_SA1_worker':True,'no_reset_between_invocations':True,'request_sequence':[1,2],'per_job_exact_logical_memory_and_dynamic_register_match':True,'per_job_exact_source_path_and_16_instruction_shim_times_10':True,'all_nonstack_WRAM_IRAM_BWRAM_guards':True,'private_stack_guard_exclusions':{'SCPU_WRAM':[[0x1ffc,0x2000]],'IRAM':[[0x1d5,0x1f0]]},'DMA_channel0_preserved_with_two_distinct_seeds':True,'passive_per_job_memory_snapshots_on_and_off':True,'full_final_state_identity':len(runs)==3,'entry_register_sets_distinct':False,'layout':meta,'runs':runs,'linked_object_sha256':[sha(p.read_bytes()) for p in objects],'scope':'Two sampled jobs, full sparse input 2 reseeded by CPU literals outside interface; existing SA1 worker computes both without reset. CPU function RTL included; caller JSL, cold ready, reseed excluded. Protocol/control reuse only; not natural game continuation, resident-state delta refresh, complete interrupt preservation, or frame-speed result.'}
(R/'evidence'/(stem+'.json')).write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({k:v for k,v in row.items() if k not in ['layout','runs','linked_object_sha256']}),flush=True)
