#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Intentionally wrong private fixtures must fail the trusted-profile verifier."""
import json,subprocess,sys,os,copy
from pathlib import Path
from build_fixture import build_fixture
from verify_cases import verify
R=Path(__file__).resolve().parents[1]
W=Path(os.environ.get('SFC_CASE_DIR',R/'private'));ROMS=Path(os.environ.get('SFC_ROM_DIR',W/'roms'));PROBE=Path(os.environ.get('SFC_PROBE',R/'private/profile-probe'));IPL=Path(os.environ.get('SFC_IPL',R.parent/'sfc-sa1-rom-20261011/private/ipl.rom'))
(W/'resources').mkdir(exist_ok=True);(W/'evidence').mkdir(exist_ok=True)

results=[]
for title,kind in [('chou-makaimura-jp','missing-bank-relocation'),('contra-spirits-jp','missing-copyback')]:
 profile=next((R/'profiles').glob(title+'-*.json'));p=json.loads(profile.read_text());bad=copy.deepcopy(p)
 if kind=='missing-bank-relocation':bad['kernel']['data_relocations']=[]
 else:bad['transfers']['outputs']=[]
 case=W/f'capture-{title}.case0';ctx=json.loads(Path(str(case)+'.json').read_text())['entry'];rom,info=build_fixture((ROMS/f'{title}.sfc').read_bytes(),bad,ctx)
 path=W/f'negative-{kind}.sfc';path.write_bytes(rom);out=W/f'negative-{kind}'
 args=[str(PROBE),str(path),str(R/'source/sa1-2m.bml'),str(IPL),'2',str(out),str(R/'source/capture-inputs.txt'),'fixture',f'{info["entry_pc"]:x}',f'{info["return_pc"]:x}','1',str(case)]
 subprocess.run([sys.executable,str(R/'tools/run_bounded.py'),'--record',str(W/f'resources/negative-{kind}.json'),'--',*args],check=True)
 result=verify(p,case,W/f'oracle-{title}-0.case0',Path(str(out)+'.case0'));assert not result['passed'];results.append({'title':title,'mutation':kind,'detected':not result['passed'],'checks':result['checks']})
(W/'evidence/negative-execution.json').write_text(json.dumps({'all_detected':all(x['detected'] for x in results),'cases':results},indent=2)+'\n')
