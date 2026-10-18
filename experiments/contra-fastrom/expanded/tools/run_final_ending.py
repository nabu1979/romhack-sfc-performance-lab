#!/usr/bin/env python3
import os,subprocess,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];env=dict(os.environ,CONTRA_ROM_DIR=str(r/'private/revision-final'))
for part in ['cards','credits1','credits2','terminal','return-title']:
 prefix='final-ending-'+part
 with (r/'results'/(prefix+'-suite.log')).open('w') as log:
  for v in ['original','control','fast']:
   if (r/'results'/(prefix+'-'+v+'-provenance.json')).exists():
    import json
    existing=json.loads((r/'results'/(prefix+'-'+v+'-provenance.json')).read_text())
    if existing['exit_code']==0 and existing['completed_video_frames']==existing['frames']:continue
    raise SystemExit('Incomplete existing run: '+prefix+'-'+v)
   subprocess.run([sys.executable,str(r/'tools/replay_case.py'),'hard-ending-'+part+'-original','--variant',v,'--name',prefix+'-'+v,'--memsel','0'],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
  subprocess.run([sys.executable,str(r/'tools/compare_cases.py'),prefix,'--prefix',prefix],stdout=log,stderr=subprocess.STDOUT,check=False)
 print(prefix,flush=True)
