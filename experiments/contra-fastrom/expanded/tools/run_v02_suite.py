#!/usr/bin/env python3
"""Finite final-hash regression replay. Leaves use identical owner-derived states."""
import concurrent.futures,json,os,subprocess,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];t=r/'tools'
cases=[('revised-air-target-original','v02-air-target','auto'),('revised-air-death-original','v02-air-death','0'),('revised-air-continue-original','v02-air-continue','auto'),('revised-heavy-original','v02-heavy','auto'),('revised-cold-original','v02-cold','auto'),('sarl-roulette-original','v02-sarl-roulette','0'),('final-sarl-native-entry-original','v02-sarl-native-entry','auto'),('mode7-s5-2pa-original','v02-mode7-s5-2pa','auto'),('mode7-s2-2pb-original','v02-mode7-s2-2pb','auto'),('final-stage6-2pa-original','v02-stage6-2pa','auto'),('hard-ending-terminal-original','v02-ending-terminal','0'),('hard-ending-return-title-original','v02-ending-return-title','auto')]
env=dict(os.environ,CONTRA_ROM_DIR=str(r/'private/revision-v02'))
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
