#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Explicitly synthetic inputs, separate from captured live-job evidence."""
import json,subprocess,sys,os
from pathlib import Path
from build_fixture import build_fixture
from verify_cases import verify
R=Path(__file__).resolve().parents[1]
W=Path(os.environ.get('SFC_CASE_DIR',R/'private'));ROMS=Path(os.environ.get('SFC_ROM_DIR',W/'roms'));PROBE=Path(os.environ.get('SFC_PROBE',R/'private/profile-probe'));IPL=Path(os.environ.get('SFC_IPL',R.parent/'sfc-sa1-rom-20261011/private/ipl.rom'))
(W/'resources').mkdir(exist_ok=True);(W/'evidence').mkdir(exist_ok=True)
title='contra-spirits-jp';p=json.loads((R/f'profiles/{title}-state-leaf.json').read_text());source=(ROMS/f'{title}.sfc').read_bytes();records=[]
vectors=[(0,0,0x8000,0),(0,0x8000,0x8000,1),(0x8000,1,0xffff,0),(0xffff,0xffff,0xffff,0xc5)]
for i,(e8,fallback,ea,status) in enumerate(vectors):
 base=W/f'capture-{title}.case0';state=bytearray(Path(str(base)+'.input').read_bytes());regs=json.loads(Path(str(base)+'.json').read_text())['entry'];regs[5]=status
 for off,val in [(0xe8,e8),(0x3a,fallback),(0xea,ea)]:state[off:off+2]=val.to_bytes(2,'little')
 seed=W/f'synthetic-{i}';Path(str(seed)+'.input').write_bytes(state);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs))+'\n');rom,info=build_fixture(source,p,regs);rp=Path(str(seed)+'.sfc');rp.write_bytes(rom)
 for mode in ['oracle','fixture']:
  target=W/f'synthetic-{i}-{mode}';entry=p['kernel']['source_pc'] if mode=='oracle' else info['entry_pc'];ret=entry+46 if mode=='oracle' else info['return_pc'];args=[str(PROBE),str(ROMS/f'{title}.sfc' if mode=='oracle' else rp),str(R/'source/lorom-1m.bml' if mode=='oracle' else R/'source/sa1-2m.bml'),str(IPL),'2',str(target),str(R/'source/capture-inputs.txt'),mode,f'{entry:x}',f'{ret:x}','1',str(seed)]
  subprocess.run([sys.executable,str(R/'tools/run_bounded.py'),'--record',str(W/f'resources/synthetic-{i}-{mode}.json'),'--',*args],check=True)
 oracle=W/f'synthetic-{i}-oracle.case0';r=verify(p,oracle,oracle,W/f'synthetic-{i}-fixture.case0');assert r['passed'];r.update(case=i,input_kind='explicitly synthetic, not a captured live game job',branch_offsets=[pc-p['kernel']['source_pc'] for pc in json.loads(Path(str(oracle)+'.json').read_text())['trace']]);records.append(r)
(W/'evidence/synthetic-case-results.json').write_text(json.dumps({'all_passed':all(x['passed'] for x in records),'vectors_e8_3a_ea_p':vectors,'cases':records},indent=2)+'\n')
