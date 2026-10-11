#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""258 sequential jobs, including byte sequence wrap, outside the game loop."""
import json,subprocess,sys,os
from pathlib import Path
from build_fixture import build_fixture
from verify_cases import ranges
R=Path(__file__).resolve().parents[1]
W=Path(os.environ.get('SFC_CASE_DIR',R/'private'));ROMS=Path(os.environ.get('SFC_ROM_DIR',W/'roms'));PROBE=Path(os.environ.get('SFC_PROBE',R/'private/profile-probe'));IPL=Path(os.environ.get('SFC_IPL',R.parent/'sfc-sa1-rom-20261011/private/ipl.rom'))
(W/'resources').mkdir(exist_ok=True);(W/'evidence').mkdir(exist_ok=True)
records=[]
for title in ['contra-spirits-jp','chou-makaimura-jp']:
 p=json.loads(next((R/'profiles').glob(title+'-*.json')).read_text());source=(ROMS/f'{title}.sfc').read_bytes();seed=W/f'capture-{title}.case0';regs=json.loads(Path(str(seed)+'.json').read_text())['entry'];stems={}
 for mode in ['original','sa1']:
  original=mode=='original';rom,info=build_fixture(source,p,regs,repeat=True,original_call=original);rompath=W/f'repeat-{title}-{mode}.sfc';rompath.write_bytes(rom);stem=W/f'repeat-{title}-{mode}';stems[mode]=stem;entry=p['kernel']['source_pc'] if original else info['entry_pc'];ret=entry+p['kernel']['bytes']-1 if original else info['return_pc']
  args=[str(PROBE),str(rompath),str(R/'source/sa1-2m.bml'),str(IPL),'8',str(stem),str(R/'source/capture-inputs.txt'),'fixture',f'{entry:x}',f'{ret:x}','258',str(seed)]
  subprocess.run([sys.executable,str(R/'tools/run_bounded.py'),'--record',str(W/f'resources/repeat-{title}-{mode}.json'),'--',*args],check=True)
 out=ranges(p,'outputs');inp=ranges(p,'inputs');results=[]
 for i in range(258):
  paths=[Path(str(stems[x])+f'.case{i}') for x in ['original','sa1']];j=[json.loads(Path(str(x)+'.json').read_text()) for x in paths];b=[Path(str(x)+'.output').read_bytes() for x in paths];a=[Path(str(x)+'.input').read_bytes() for x in paths]
  checks={'contracted_inputs_equal':all(a[0][n]==a[1][n] for n in inp),'outputs_equal':all(b[0][n]==b[1][n] for n in out),'entry_context_equal':j[0]['entry']==j[1]['entry'],'exit_context_equal':j[0]['exit']==j[1]['exit']};assert all(checks.values()),(title,i,checks);results.append({'job':i+1,'checks':checks,'original_mc':j[0]['cycles'],'interface_mc':j[1]['cycles']})
 records.append({'title':title,'jobs':258,'all_passed':True,'request_byte_wrap_exercised':True,'scope':'synthetic sequential replay of the same audited kernel with evolving RAM; initial data from one real capture; context reset by ROM caller every time','results':results})
(W/'evidence/repeat-protocol.json').write_text(json.dumps({'all_passed':True,'cases':records},indent=2)+'\n')
