#!/usr/bin/env python3
"""Finite final-hash regression replay. Leaves use identical owner-derived states."""
import concurrent.futures,json,os,subprocess,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];t=r/'tools'
cases=[('revised-air-target-original','final-air-target','auto'),('revised-air-death-original','final-air-death','0'),('revised-air-continue-original','final-air-continue','auto'),('revised-heavy-original','final-heavy','auto'),('revised-cold-original','final-cold','auto'),('sarl-roulette-original','final-sarl-roulette','0'),('fixture-sarl-finisher-original','final-sarl-finisher','0'),('hard-final-heli-original','final-hard-final-heli','0'),('fixture-final-brain-finisher-original','final-brain-finisher','0'),('final-brain-downshot-original','final-brain-defeat','0'),('hard-ending-original','final-hard-ending','0'),('mode7-s5-2pa-original','final-mode7-s5-2pa','auto'),('mode7-s2-2pb-original','final-mode7-s2-2pb','auto')]
env=dict(os.environ,CONTRA_ROM_DIR=str(r/'private/revision-final'))
def group(spec):
 source,prefix,memsel=spec
 with (r/'results'/(prefix+'-suite.log')).open('w') as log:
  for v in ['original','control','fast']:
   if (r/'results'/(prefix+'-'+v+'-provenance.json')).exists():
    import json
    existing=json.loads((r/'results'/(prefix+'-'+v+'-provenance.json')).read_text())
    if existing['exit_code']==0 and existing['completed_video_frames']==existing['frames']:continue
    raise SystemExit('Incomplete existing run: '+prefix+'-'+v)
   cmd=[sys.executable,str(t/'replay_case.py'),source,'--variant',v,'--name',prefix+'-'+v,'--memsel',memsel]
   subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
  subprocess.run([sys.executable,str(t/'compare_cases.py'),prefix,'--prefix',prefix],stdout=log,stderr=subprocess.STDOUT,check=False)
 return prefix
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for name in pool.map(group,cases):print(name,flush=True)
