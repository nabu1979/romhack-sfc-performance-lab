#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded title-to-first-stage interrupt-contract experiment and controls."""
import argparse,os,subprocess,sys,json,hashlib
from pathlib import Path
from workspace import ROOT
from build_publication_probe import build
from check_publication import verify
from check_chou_boundaries import check
p=argparse.ArgumentParser();p.add_argument('--rom-dir',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args();W=Path(a.out).resolve();assert not W.exists(),'new output directory required'
for n in ['private','resources','evidence']:(W/n).mkdir(parents=True)
pfile=ROOT/'profiles/chou-makaimura-jp-oam-init-publication.json';profile=json.loads(pfile.read_text());rom,info=build((Path(a.rom_dir)/'chou-makaimura-jp.sfc').read_bytes(),profile,delay=65535);target=W/'private/chou-publication-delayed.sfc';target.write_bytes(rom);(W/'private/probe-build.json').write_text(json.dumps(info,indent=2)+'\n')
env={**os.environ,'SFC_DYNAMIC_WORK':str(W),'SFC_ROM_DIR':str(Path(a.rom_dir).resolve()),'SFC_IPL':str(Path(a.ipl).resolve()),'SFC_PROBE':str(Path(a.probe).resolve()),'SFC_PUBLICATION_CONFIG':str(ROOT/'source/chou-publication-watch.txt')}
def run(name,frames,inputs,state=None,off=False):
 out=W/f'private/{name}';e=env.copy()
 if state:e['SFC_RESUME_STATE']=str(state)
 if off:e['SFC_OBSERVER_OFF']='1'
 cmd=[sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(W/f'resources/{name}.json'),'--',a.probe,str(target),str(ROOT/'source/sa1-2m.bml'),a.ipl,str(frames),str(out),str(inputs),'capture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",'2','-'];subprocess.run(cmd,env=e,check=True)
 if not off:
  r=verify(pfile,Path(str(out)+'.publication.tsv'));assert r['passed'];(W/f'evidence/{name}.json').write_text(json.dumps(r,indent=2)+'\n')
 return out
prior=None
for i in range(3):
 out=run(f'chou-chain-{i}',900,ROOT/'source'/('capture-chou-inputs.txt' if i==0 else 'chou-resume-inputs.txt'),prior);prior=Path(str(out)+'.state')
on=run('chou-gameplay',600,ROOT/'source/no-input.txt',prior);off=run('chou-gameplay-off',600,ROOT/'source/no-input.txt',prior,True)
r={'passed':True,'checks':{}}
for ext in ['.wram','.ppm','.state']:
 b=Path(str(on)+ext).read_bytes();same=b==Path(str(off)+ext).read_bytes();assert same;r['checks'][ext]={'equal':same,'sha256':hashlib.sha256(b).hexdigest()}
(W/'evidence/noninterference.json').write_text(json.dumps(r,indent=2)+'\n');r=check(Path(str(on)+'.publication-boundaries.tsv'));assert r['passed'];(W/'evidence/gameplay-boundaries.json').write_text(json.dumps(r,indent=2)+'\n')
subprocess.run([sys.executable,str(ROOT/'tools/run_publication_controls.py')],env={k:v for k,v in env.items() if k!='SFC_PUBLICATION_CONFIG'},check=True)
print(json.dumps({'complete':True,'private_workspace':str(W),'scope':'bounded first-stage interrupt/publication contract; no released full-game SA1 port'}))
