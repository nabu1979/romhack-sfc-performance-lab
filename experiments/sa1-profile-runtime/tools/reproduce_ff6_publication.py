#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite original-game phase challenge; active tests explicitly separated."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from workspace import ROOT
p=argparse.ArgumentParser();p.add_argument('--ff6',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args();w=Path(a.out).resolve();assert not w.exists(),'new private directory required'
for name in ['check_ff6_all_palette_publication.py','check_ff6_phase_challenge.py','check_ff6_phase_artifact_faults.py']:assert (ROOT/'tools'/name).is_file(),'missing checker: '+name
for n in ['private','evidence','resources']:(w/n).mkdir(parents=True)
source=Path(a.ff6).resolve();before=hashlib.sha256(source.read_bytes()).hexdigest();assert before=='7187333502021addc80ce27d5b0b4316dcac9318871e1c3ed5ed474b10177b65'
env=dict({k:v for k,v in os.environ.items() if not k.startswith('SFC_')},SFC_DYNAMIC_WORK=str(w),SFC_IPL=str(Path(a.ipl).resolve()),SFC_PROBE=str(Path(a.probe).resolve()))
watch=w/'private/publication.config';watch.write_text('7e71bf ffffff 17\ne0 f3\n3000 3b00\n')
for name,force in [('control',None),('valid',0x100),('early',0x81),('unfinished',0x100)]:
 extra=dict(SFC_SYNTHETIC_SAVE='0',SFC_SAVE_MAPPER='hirom',SFC_ROOT_RETURN_BYTES='2',SFC_CAPTURE_STRIDE='1',SFC_PUBLICATION_GATE_BYTES='1',SFC_PUBLICATION_CONFIG=str(watch),SFC_TRANSFER_JOB_TRACE='1')
 if force is not None:
  config=w/f'private/{name}.config';config.write_text(f'6 7e7346 9 7530 91 17 {force:x} 0\n');extra['SFC_PHASE_CHALLENGE']=str(config)
 cmd=[sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(w/f'resources/{name}.json'),'--',a.probe,source,ROOT/'source/ff6-source.bml',a.ipl,372 if name=='unfinished' else 520,w/f'private/{name}',ROOT/'source/no-input.txt','capture','7e7334','7e734d',10,'-']
 r=subprocess.run(list(map(str,cmd)),env=env|extra,stdout=subprocess.DEVNULL)
 if name=='unfinished':
  phase=json.loads((w/'private/unfinished.phase-summary.json').read_text());assert r.returncode==48 and phase['started'] and not phase['finished'];assert not (w/'private/unfinished.case5.json').exists();(w/'evidence/incomplete-challenge-rejection.json').write_text(json.dumps(dict(passed=True,expected_returncode=48,observed_returncode=r.returncode,phase=phase,scope='intentionally shortened window; not a successful emulation run'),indent=2)+'\n')
 else:assert r.returncode==0,(name,r.returncode)
subprocess.run([sys.executable,str(ROOT/'tools/run_ff6_palette_pairs.py'),str(source),str(w/'private/control')],env=env,check=True)
# Checkers consume only completed artifacts and explicitly distinguish the fault.
for name,args in [('check_ff6_all_palette_publication.py',['--prefix',w/'private/control','--rom',source,'--out',w/'evidence/natural-publication.json']),('check_ff6_phase_challenge.py',['--control',w/'private/control','--valid',w/'private/valid','--early',w/'private/early','--out',w/'evidence/phase-challenge.json'])]:
 subprocess.run([sys.executable,str(ROOT/'tools'/name),*map(str,args)],env=env,check=True)
subprocess.run([sys.executable,str(ROOT/'tools/check_ff6_phase_artifact_faults.py'),'--control',str(w/'private/control'),'--valid',str(w/'private/valid'),'--early',str(w/'private/early'),'--out',str(w/'evidence/phase-artifact-rejections.json')],env=env,check=True)
assert before==hashlib.sha256(source.read_bytes()).hexdigest();(w/'evidence/source-immutability.json').write_text(json.dumps(dict(passed=True,sha256=before,user_save_input=False),indent=2)+'\n');print(json.dumps(dict(passed=True,scope='five isolated profiles plus original-game delayed-publication protocol; no live SA1 integration')))
