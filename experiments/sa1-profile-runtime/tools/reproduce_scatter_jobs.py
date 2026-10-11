#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite RS1 natural-capture/scatter-worker stage; private artifacts only."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from workspace import ROOT
p=argparse.ArgumentParser();p.add_argument('--rs1',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args()
w=Path(a.out).resolve();assert not w.exists(),'use a new private output directory'
for n in ['private','evidence','resources']:(w/n).mkdir(parents=True)
source=Path(a.rs1).resolve();before=hashlib.sha256(source.read_bytes()).hexdigest();assert before=='c4f6339bc8ca41874cfb2922018da5ff695e9208e00c94e3abfdd7907fa04c8b'
env=dict({k:v for k,v in os.environ.items() if not k.startswith('SFC_')},SFC_DYNAMIC_WORK=str(w),SFC_IPL=str(Path(a.ipl).resolve()),SFC_PROBE=str(Path(a.probe).resolve()))
def py(name,args,extra=None):subprocess.run([sys.executable,str(ROOT/'tools'/name),*map(str,args)],env=env|dict(extra or {}),check=True)
config=w/'private/publication.config';config.write_text('008488 00898f 1205\n121c 122e\n10308 10446\n12b50 12b5a\n')
for flag in [0,1]:
 name='rs1-on' if flag else 'rs1-off'
 py('run_bounded.py',['--record',w/f'resources/{name}.json','--',a.probe,source,ROOT/'source/rs1-source.bml',a.ipl,600,w/f'private/{name}',ROOT/'source/no-input.txt','capture','0387c6','038812',4,'-'],{'SFC_SYNTHETIC_SAVE':'0','SFC_SAVE_MAPPER':'lorom','SFC_ROOT_RETURN_BYTES':'2','SFC_CAPTURE_STRIDE':'60','SFC_PUBLICATION_GATE_BYTES':'1','SFC_PUBLICATION_CONFIG':str(config),**({'SFC_TRANSFER_JOB_TRACE':'1'} if flag else {})})
assert (w/'private/rs1-on.job-transfer.tsv').exists() and not (w/'private/rs1-off.job-transfer.tsv').exists()
suffix=['.wram','.ppm','.save-final','.save-file','.save-reloaded']+[f'.case{i}'+s for i in range(4) for s in ['.input','.output','.json','.bus.tsv']]
checks={s:(w/('private/rs1-on'+s)).read_bytes()==(w/('private/rs1-off'+s)).read_bytes() for s in suffix};assert all(checks.values())
(w/'evidence/observer-noninterference.json').write_text(json.dumps(dict(passed=True,checks=checks,scope='unfiltered hardware-transfer trace on/off; unchanged publication observer enabled in both'),indent=2)+'\n')
py('check_rs1_natural_job.py',['--prefix',w/'private/rs1-on','--rom',source,'--out',w/'evidence/rs1-natural-job.json'])
py('check_rs1_transfer_trace.py',['--prefix',w/'private/rs1-on','--out',w/'evidence/hardware-transfer-census.json'])
py('run_rs1_scatter.py',[source,w/'private/rs1-on'])
py('run_scatter_edges.py',[source,w/'private/rs1-on.case0'])
py('run_scatter_faults.py',[source,w/'private/rs1-on.case0',w/'private/scatter-oracle0.case0'])
py('check_scatter_artifact_faults.py',['--rom',source,'--capture',w/'private/rs1-on.case0','--oracle',w/'private/scatter-oracle0.case0','--fixture',w/'private/scatter-sa1-0','--out',w/'evidence/contradictory-artifact-controls.json'])
assert before==hashlib.sha256(source.read_bytes()).hexdigest();(w/'evidence/source-immutability.json').write_text(json.dumps(dict(passed=True,sha256=before,user_save_input=False),indent=2)+'\n')
print(json.dumps(dict(passed=True,scope='natural original captures and isolated worker; no live HDMA/game/save adapter')))
