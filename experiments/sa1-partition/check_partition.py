#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,hashlib,sys,subprocess,os
from pathlib import Path
from make_partition_fixture import generate
R=Path(__file__).resolve().parent;name=sys.argv[1];mode=sys.argv[2] if len(sys.argv)>2 else 'sa1';tag=os.environ.get('SFC_RUN_TAG','a');variants=['on1','off','on2'] if 'repeat' in sys.argv[3:] else ['on1'];case=json.loads((R/'contracts/private'/f'{name}.json').read_text());rom,values,meta=generate(case,mode);stem=f'{name}-{mode}-{tag}';rp=R/'private'/(stem+'.sfc');ip=R/'private'/(stem+'.input');rp.write_bytes(rom);ip.write_bytes(values);runs=[]
for variant in variants:
 dump=R/'private'/(stem+'-'+variant+'.bin');rec=R/'resources'/(stem+'-'+variant+'.json');args=[str(R/'source/partition-probe'),str(rp),str(R/'source/manifest.bml'),str(ip),str(dump),mode]+(['observer-off'] if variant=='off' else [])
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(rec),'--']+args,check=True)
 obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);data=dump.read_bytes();assert len(data)==264192;wr=data[:131072];ir=data[131072:133120];bw=data[133120:];ew=bytearray([0xa5])*131072;ei=bytearray([0x5a])*2048;eb=bytearray([0x96])*131072
 if mode=='sa1':ew[0x8000:0x8100]=rom[0x80100:0x80200];ew[0x1fd:0x200]=bytes([0x24,0,0]);ei[0x400:0x500]=rom[0x81000:0x81100]
 for ad,v in case['input_bytes']+case['expected_writes']:
  if mode=='sa1':eb[ad]=v
  else:ew[ad]=v
 def assert_memory(actual,expected,excluded,label):
  diffs=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b and not any(lo<=i<hi for lo,hi in excluded)]
  assert not diffs,(name,mode,label,len(diffs),[hex(i) for i in diffs[:12]])
 assert_memory(bw,eb,[],'BW');assert_memory(ir,ei,[(0x1d5 if case['partition']=='wide' else 0x1ea,0x1f0)] if mode=='sa1' else [],'IRAM');assert_memory(wr,ew,[(0x1fd,0x200),(0x1fc0,0x2000)] if mode=='scpu' else [],'WRAM')
 if variant!='off':
  assert obs['complete'];r=case['entry'];want=[r['a'],r['x'],r['y'],r['p'],0x6000 if mode=='sa1' else 0,r['dbr'],0x1ec if mode=='sa1' else 0x1ffc,0];assert obs['entry']==want,('entry ABI',name)
  r=case['expected'];want=[r['a'],r['x'],r['y'],r['p'],0x6000 if mode=='sa1' else 0,0x40 if mode=='sa1' and r['dbr']==0x7e else r['dbr'],0x1ef if mode=='sa1' else 0x1fff,0];assert obs['exit']==want,('exit ABI',name)
  if mode=='sa1':
   shim=[0x20400+n for n in [0,1,3,4,7,11,12,13,14,17,21,22,23,24,25,26]]
   assert [pc for pc in obs['path'] if 0x20400<=pc<0x20500]==shim*len(case['math_transactions']),('shim sequence/count',name)
  path=[pc for pc in obs['path'] if not (mode=='sa1' and 0x20400<=pc<0x20500)]
  if path!=case['original_path']:
   i=next((i for i,(a,b) in enumerate(zip(path,case['original_path'])) if a!=b),min(len(path),len(case['original_path'])));raise AssertionError(('path mismatch',name,i,len(path),len(case['original_path']),[hex(p) for p in path[max(0,i-3):i+4]],[hex(p) for p in case['original_path'][max(0,i-3):i+4]]))
 else:assert not obs['complete'] and obs['partition_mc']==0 and not obs['path']
 runs.append({'variant':variant,'measured_partition_mc':obs['partition_mc'],'scpu_refresh_mc':obs.get('scpu_refresh_mc'),'events':obs['events'],'full_memory_sha256':hashlib.sha256(data).hexdigest(),'full_state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'private_report_sha256':hashlib.sha256(rec.with_suffix('.log').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())})
if len(runs)==3:assert len({r['full_memory_sha256'] for r in runs})==len({r['full_state_sha256'] for r in runs})==1 and all(r['events']==runs[0]['events'] for r in runs)
result={'schema_version':1,'case':name,'mode':mode,'source_trace_cpu_mc':case['source_cpu_master_cycles'],'measured_partition_mc':runs[0]['measured_partition_mc'],'scpu_refresh_mc':runs[0]['scpu_refresh_mc'],'logical_output_and_ABI_match':True,'original_path_matches_after_own_math_shim_filter':True,'full_nonstack_final_memory_guards':True,'guard_exclusions':{'IRAM':[[0x1d5 if case['partition']=='wide' else 0x1ea,0x1f0]] if mode=='sa1' else [],'SCPU_WRAM':[[509,512],[8128,8192]] if mode=='scpu' else []},'A_off_A_pass':len(runs)==3,'input_bytes':len(case['input_bytes']),'output_written_bytes':len(case['expected_writes']),'layout':meta,'runs':runs,'scope':'isolated sampled partition; no game pacing, interrupt coexistence, or handoff costs included'}
(R/'evidence'/(stem+'.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='runs'}),flush=True)
