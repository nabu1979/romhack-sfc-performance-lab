#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Recheck stored isolated runs without executing or modifying emulator artifacts."""
import json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
rows=[]
for f in sorted((R/'evidence').glob('*.json')):
 x=json.loads(f.read_text())
 if not isinstance(x,dict) or x.get('mode') not in ['sa1','scpu']:continue
 mode=x['mode'];case=json.loads((R/'contracts/private'/(x['case']+'.json')).read_text());ex={'IRAM':[[0x1d5 if case['partition']=='wide' else 0x1ea,0x1f0]] if mode=='sa1' else [],'SCPU_WRAM':[[0x1fd,0x200],[0x1fc0,0x2000]] if mode=='scpu' else []}
 for run in x['runs']:
  args=run['resources']['argv'];rom=Path(args[1]).read_bytes();dump=Path(args[4]);data=dump.read_bytes();assert len(data)==264192 and sha(data)==run['full_memory_sha256'];assert sha(Path(str(dump)+'.state').read_bytes())==run['full_state_sha256']
  rec=R/'resources'/(dump.stem+'.log');raw=rec.read_bytes();assert sha(raw)==run['private_report_sha256'];obs=json.loads(raw.splitlines()[-1])
  wr,ir,bw=data[:131072],data[131072:133120],data[133120:];ew=bytearray([0xa5])*131072;ei=bytearray([0x5a])*2048;eb=bytearray([0x96])*131072
  if mode=='sa1':ew[0x8000:0x8100]=rom[0x80100:0x80200];ew[0x1fd:0x200]=bytes([0x24,0,0]);ei[0x400:0x500]=rom[0x81000:0x81100]
  for a,v in case['input_bytes']+case['expected_writes']:(eb if mode=='sa1' else ew)[a]=v
  for actual,want,excluded in [(wr,ew,ex['SCPU_WRAM']),(ir,ei,ex['IRAM']),(bw,eb,[])]:assert all(a==b or any(lo<=i<hi for lo,hi in excluded) for i,(a,b) in enumerate(zip(actual,want)))
  if run['variant']!='off':
   assert obs['complete'];r=case['entry'];assert obs['entry']==[r['a'],r['x'],r['y'],r['p'],0x6000 if mode=='sa1' else 0,r['dbr'],0x1ec if mode=='sa1' else 0x1ffc,0]
   r=case['expected'];assert obs['exit']==[r['a'],r['x'],r['y'],r['p'],0x6000 if mode=='sa1' else 0,0x40 if mode=='sa1' and r['dbr']==0x7e else r['dbr'],0x1ef if mode=='sa1' else 0x1fff,0]
   if mode=='sa1':assert [p for p in obs['path'] if 0x20400<=p<0x20500]==[0x20400+n for n in [0,1,3,4,7,11,12,13,14,17,21,22,23,24,25,26]]*len(case['math_transactions'])
   assert [p for p in obs['path'] if not(mode=='sa1' and 0x20400<=p<0x20500)]==case['original_path']
   assert obs['partition_mc']==x['measured_partition_mc']
  else:assert not obs['complete'] and not obs['path'] and obs['partition_mc']==0
 if len(x['runs'])==3:assert len({r['full_state_sha256'] for r in x['runs']})==len({r['full_memory_sha256'] for r in x['runs']})==1
 rows.append({'source_file':f.name,'source_sha256':sha(f.read_bytes()),'runs_verified':len(x['runs']),'pass':True,'full_nonstack_final_memory_guards':True,'guard_exclusions':ex,'logical_ABI_path_and_exact_shim_reverified':True})
out={'schema_version':1,'no_emulator_execution':True,'all_pass':True,'rows':rows,'run_count':sum(r['runs_verified'] for r in rows)}
(R/'evidence/saved-isolated-revalidation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'files':len(rows),'runs':out['run_count'],'pass':True}))
