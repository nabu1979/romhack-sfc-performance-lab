#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite natural-input stage; never patch or open a user's save file."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from workspace import ROOT
p=argparse.ArgumentParser();p.add_argument('--ff6',required=True);p.add_argument('--rs1',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args()
w=Path(a.out).resolve();assert not w.exists(),'use a new private output directory'
for n in ['private','evidence','resources']:(w/n).mkdir(parents=True)
inputs={k:Path(getattr(a,k)).resolve() for k in ['ff6','rs1']};before={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in inputs.items()}
assert before=={'ff6':'7187333502021addc80ce27d5b0b4316dcac9318871e1c3ed5ed474b10177b65','rs1':'c4f6339bc8ca41874cfb2922018da5ff695e9208e00c94e3abfdd7907fa04c8b'}
env=dict({k:v for k,v in os.environ.items() if not k.startswith('SFC_')},SFC_DYNAMIC_WORK=str(w),SFC_IPL=str(Path(a.ipl).resolve()),SFC_PROBE=str(Path(a.probe).resolve()))
def py(name,args,extra=None):subprocess.run([sys.executable,str(ROOT/'tools'/name),*map(str,args)],env=env|dict(extra or {}),check=True)
def capture(title,name,frames,entry,ret,stride,config=None,gatebytes=2):
 extra={'SFC_SYNTHETIC_SAVE':'0','SFC_SAVE_MAPPER':'hirom' if title=='ff6' else 'lorom','SFC_ROOT_RETURN_BYTES':'2','SFC_CAPTURE_STRIDE':str(stride),'SFC_PUBLICATION_GATE_BYTES':str(gatebytes)}
 if config:extra['SFC_PUBLICATION_CONFIG']=str(config)
 py('run_bounded.py',['--record',w/f'resources/{name}.json','--',a.probe,inputs[title],ROOT/f'source/{title}-source.bml',a.ipl,frames,w/f'private/{name}',ROOT/'source/no-input.txt','capture',entry,ret,4,'-'],extra)
ff=w/'private/ff6-publication.config';ff.write_text('7e71bf ffffff 17\ne7 f1\n30c0 30e0\n')
rs=w/'private/rs1-publication.config';rs.write_text('008488 00898f 1205\n121c 122e\n10308 10446\n12b50 12b5a\n')
capture('ff6','ff6-on',520,'7e7334','7e734d',40,ff)
capture('ff6','ff6-off',520,'7e7334','7e734d',40)
suffix=['.wram','.ppm','.save-final','.save-file','.save-reloaded']+[f'.case{i}'+s for i in range(4) for s in ['.input','.output','.json','.bus.tsv']]
checks={s:(w/('private/ff6-on'+s)).read_bytes()==(w/('private/ff6-off'+s)).read_bytes() for s in suffix};assert all(checks.values())
(w/'evidence/observer-noninterference.json').write_text(json.dumps(dict(passed=True,checks=checks,scope='on/off fixed original run; no serialized state in synthetic-save mode'),indent=2)+'\n')
py('check_ff6_natural_publication.py',['--prefix',w/'private/ff6-on','--out',w/'evidence/ff6-original-publication.json','--compare-prefix',w/'private/ff6-off'])
py('run_captured_ff6_job.py',[inputs['ff6'],w/'private/ff6-on'])
py('run_captured_job_rejections.py',[inputs['ff6'],w/'private/ff6-on.case0'])
capture('rs1','rs1-on',600,'0387c6','038812',60,rs,1)
py('check_rs1_natural_job.py',['--prefix',w/'private/rs1-on','--rom',inputs['rs1'],'--out',w/'evidence/rs1-natural-job.json'])
assert before=={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in inputs.items()}
(w/'evidence/source-immutability.json').write_text(json.dumps(dict(passed=True,sha256=before,user_save_input=False),indent=2)+'\n')
print(json.dumps(dict(passed=True,scope='natural source observations plus FF6 isolated shared worker; no full-game adapter or RS1 worker')))
