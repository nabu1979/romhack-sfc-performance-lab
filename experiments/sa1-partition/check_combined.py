#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,hashlib,os,sys,subprocess
from pathlib import Path
from make_combined_fixture import make,R
job=int(sys.argv[1]);tag=os.environ.get('SFC_RUN_TAG','a');variants=['on1','off','on2'] if 'repeat' in sys.argv[2:] else ['on1'];returned='consumers' if 'consumers' in sys.argv[2:] else 'all';context='context' in sys.argv[2:];rom,values,meta,case=make(job,returned,context=context);stem=f'job{job}-combined-{returned}-'+('context-' if context else '')+tag;rp=R/'private'/(stem+'.sfc');ip=R/'private'/(stem+'.input');rp.write_bytes(rom);ip.write_bytes(values);runs=[]
for ad,v in case['input_bytes']+case['expected_writes']:assert ad not in range(0x1fd,0x200) and ad not in range(0x1ffc if context else 0x1ffe,0x2000) and ad<0x10000
for variant in variants:
 dump=R/'private'/(stem+'-'+variant+'.bin');rec=R/'resources'/(stem+'-'+variant+'.json');args=[str(R/'source/partition-probe'),str(rp),str(R/'source/manifest.bml'),str(ip),str(dump),'combined']+(['observer-off'] if variant=='off' else [])
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(rec),'--']+args,check=True)
 obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);data=dump.read_bytes();assert len(data)==264192;wr=data[:131072];ir=data[131072:133120];bw=data[133120:];ew=bytearray([0xa5])*131072;ei=bytearray([0x5a])*2048;eb=bytearray([0x96])*131072
 ew[0x10000:0x20000]=rom[0x90000:0xa0000];ew[0x1fd:0x200]=bytes([0x24,0,0]);ei[0x400:0x500]=rom[0x81000:0x81100];ei[0x200]=1;ei[0x201]=1 if context else 0;ei[0x202]=1
 if context:ei[0x203]=1;ei[0x220:0x227]=bytes([255])*7
 for base,r in [(0x204,case['entry']),(0x20c,case['expected'])]:
  for delta,k in [(0,'a'),(2,'x'),(4,'y')]:ei[base+delta:base+delta+2]=r[k].to_bytes(2,'little')
  ei[base+6]=r['p']
 for ad,v in case['input_bytes']:ew[ad]=v;eb[ad]=v
 for ad,v in case['expected_writes']:
  eb[ad]=v
  if ad in case['return_addresses']:ew[ad]=v
 def guard(actual,expected,excluded,name):
  diff=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b and not any(lo<=i<hi for lo,hi in excluded)]
  assert not diff,(stem,name,len(diff),[hex(i) for i in diff[:12]])
 guard(wr,ew,[(0x1ffc if context else 0x1ffe,0x2000)],'WRAM');guard(bw,eb,[],'BW');guard(ir,ei,[(0x1d5,0x1f0)],'IRAM')
 if variant!='off':
  assert obs['complete'] and obs['interface_complete'];r=case['entry'];assert obs['entry']==[r['a'],r['x'],r['y'],r['p'],0x6000,1,0x1ec,0];assert obs['interface_entry']==[r['a'],r['x'],r['y'],r['p'],0,1,0x1ffc if context else 0x1fff,0]
  if context:assert obs['dma_entry']==obs['dma_exit']==[255]*7
  r=case['expected'];assert obs['exit']==[r['a'],r['x'],r['y'],r['p'],0x6000,1,0x1ef,0];assert obs['interface_exit']==[r['a'],r['x'],r['y'],r['p'],0,1,0x1fff,0]
  shim=[0x20400+n for n in [0,1,3,4,7,11,12,13,14,17,21,22,23,24,25,26]];assert [pc for pc in obs['path'] if 0x20400<=pc<0x20500]==shim*len(case['math_transactions'])
  assert obs['path'].count(meta['interpartition_jsl_pc'])==1
  path=[pc for pc in obs['path'] if not 0x20400<=pc<0x20500 and pc!=meta['interpartition_jsl_pc']];assert path==case['original_path']
 else:assert not obs['complete'] and not obs['interface_complete'] and obs['partition_mc']==obs['handoff_mc']==0 and not obs['path']
 runs.append({'variant':variant,'whole_interface_mc':obs['handoff_mc'],'SA1_combined_mc_including_interpartition_JSL':obs['partition_mc'],'full_memory_sha256':hashlib.sha256(data).hexdigest(),'full_state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'private_report_sha256':hashlib.sha256(rec.with_suffix('.log').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())})
if len(runs)==3:
 assert len({r['full_memory_sha256'] for r in runs})==len({r['full_state_sha256'] for r in runs})==1
 assert runs[0]['whole_interface_mc']==runs[2]['whole_interface_mc'] and runs[0]['SA1_combined_mc_including_interpartition_JSL']==runs[2]['SA1_combined_mc_including_interpartition_JSL']
row={'schema_version':1,'job':job,'input_bytes':len(case['input_bytes']),'candidate_written_bytes':len(case['expected_writes']),'returned_bytes':len(case['return_addresses']),'return_contract':returned,'whole_interface_mc':runs[0]['whole_interface_mc'],'SA1_combined_mc_including_interpartition_JSL':runs[0]['SA1_combined_mc_including_interpartition_JSL'],'source_selected_CPU_mc':case['source_cpu_master_cycles'],'logical_output_register_path_match':True,'A_off_A_pass':len(runs)==3,'full_nonstack_memory_guards':True,'private_stack_guard_exclusions':{'SCPU_WRAM':[[0x1ffc if context else 0x1ffe,0x2000]],'IRAM':[[0x1d5,0x1f0]]},'layout':meta,'runs':runs,'scope':'same sampled combined job, full sparse inputs and explicit return contract, real copies plus dynamic ABI plus game computation; cold boot/code placement and game interrupt/pacing/PPU behavior excluded'}
(R/'evidence'/(stem+'.json')).write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({k:v for k,v in row.items() if k not in ['runs','layout']}),flush=True)
