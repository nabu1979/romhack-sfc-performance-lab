#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Replay existing private captures through the changed core/frontend."""
import argparse,json,os,sys,subprocess
from pathlib import Path
from workspace import ROOT
from build_fixture import build_fixture
from verify_cases import verify
from check_bus_contract import compare
p=argparse.ArgumentParser();p.add_argument('--baseline-work',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args();w=Path(a.out).resolve();assert not w.exists()
for n in ['private','resources','evidence']:(w/n).mkdir(parents=True)
results=[]
for title,job in [('chou-makaimura-jp','oam-init'),('akumajou-dracula-jp','state-leaf'),('contra-spirits-jp','state-leaf')]:
 p=json.loads((ROOT/f'profiles/{title}-{job}.json').read_text());source=Path(a.baseline_work)/f'private/roms/{title}.sfc';rom=source.read_bytes()
 for i in range(2):
  cap=Path(a.baseline_work)/f'private/capture-{title}.case{i}';regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];seed=w/f'private/{title}-{i}-seed';Path(str(seed)+'.input').write_bytes(Path(str(cap)+'.input').read_bytes());Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)));f,info=build_fixture(rom,p,regs);target=w/f'private/{title}-{i}.sfc';target.write_bytes(f);stems=[]
  for mode in ['oracle','fixture']:
   o=w/f'private/{title}-{i}-{mode}';stems.append(o);pc=p['kernel']['source_pc'] if mode=='oracle' else info['entry_pc'];ret=pc+p['kernel']['bytes']-1 if mode=='oracle' else info['return_pc'];manifest=ROOT/('source/lorom-1m.bml' if mode=='oracle' else 'source/sa1-2m.bml')
   subprocess.run([sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(w/f'resources/{title}-{i}-{mode}.json'),'--',a.probe,str(source if mode=='oracle' else target),str(manifest),a.ipl,'2',str(o),str(ROOT/'source/no-input.txt'),mode,f'{pc:x}',f'{ret:x}','1',str(seed)],check=True,stdout=subprocess.DEVNULL)
  v=verify(p,cap,Path(str(stems[0])+'.case0'),Path(str(stems[1])+'.case0'));legacy=json.loads(Path(str(cap)+'.json').read_text());v['unobserved_historical_fields']=[]
  if 'return_pc' not in legacy:
   v['checks'].pop('capture_actual_return_pc_and_stack');v['unobserved_historical_fields']=['original capture actual return PC absent in historical format; fresh oracle/interface/worker returns checked'];v['passed']=all(v['checks'].values())
  b=compare(p,{'descriptor_bus_ranges':[],'source_bus_range':[0,0]},Path(str(stems[0])+'.case0'),Path(str(stems[1])+'.sa1'));assert v['passed'] and b['passed'];results.append({'title':title,'case':i,'state':v,'bus':b})
(w/'evidence/historical-capture-replay.json').write_text(json.dumps({'passed':True,'cases':results,'scope':'same existing original-game inputs, fresh isolated oracle and SA1 worker; not new gameplay coverage'},indent=2)+'\n');print(json.dumps({'passed':True,'cases':len(results)}))
