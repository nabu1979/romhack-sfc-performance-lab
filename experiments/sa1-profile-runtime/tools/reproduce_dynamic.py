#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded source-ROM capture and dynamic-contract reproduction, private outputs."""
import argparse,os,subprocess,sys,json,hashlib
from pathlib import Path
from workspace import ROOT
p=argparse.ArgumentParser();p.add_argument('--rom-dir',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args();W=Path(a.out).resolve();assert not W.exists(),'new output directory required'
for n in ['private','resources','evidence']:(W/n).mkdir(parents=True)
env={**os.environ,'SFC_DYNAMIC_WORK':str(W),'SFC_ROM_DIR':str(Path(a.rom_dir).resolve()),'SFC_IPL':str(Path(a.ipl).resolve()),'SFC_PROBE':str(Path(a.probe).resolve())}
def run(name,cmd,extra=None):
 subprocess.run([sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(W/'resources'/f'{name}.json'),'--',*map(str,cmd)],env={**env,**(extra or {})},check=True)
# Four descriptor identities observed in ordinary intro. 2400 frames are bounded;
# the title-specific reachability recipe is deliberately not part of the core.
prefix=W/'private/palette-tail-unique-2400'
run('capture-contra-dynamic',[a.probe,Path(a.rom_dir)/'contra-spirits-jp.sfc',ROOT/'source/lorom-1m.bml',a.ipl,2400,prefix,ROOT/'source/no-input.txt','capture','9aca','9b36',4,'-'],{'SFC_UNIQUE_DESCRIPTOR':'1'})
for script in ['run_dynamic_cases.py','run_dynamic_rejections.py']:
 subprocess.run([sys.executable,str(ROOT/'tools'/script)],env=env,check=True)
print(json.dumps({'complete':True,'private_workspace':str(W),'scope':'4 original-game inputs, isolated CPU/SA1 equivalence and runtime rejection; no live palette hook'}))
