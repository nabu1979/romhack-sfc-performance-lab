#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,sys,subprocess,hashlib
from pathlib import Path
from build_fixture import build_fixture
from dynamic_contract import resolve_dynamic,observation_profile
from verify_cases import verify
from check_bus_contract import compare
from workspace import ROOT,WORK,ROM_DIR,IPL,PROBE
R=WORK;tag=('-'+sys.argv[1]) if len(sys.argv)>1 else '';source=ROM_DIR/'contra-spirits-jp.sfc';rom=source.read_bytes();p=json.loads((ROOT/'profiles/contra-spirits-jp-palette-tail.json').read_text());results=[]
def run(name,args):subprocess.run([sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(R/'resources'/f'{name}.json'),'--',str(PROBE),*map(str,args)],check=True,stdout=subprocess.DEVNULL)
for index in range(4):
 cap=R/f'private/palette-tail-unique-2400.case{index}';regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];Path(str(cap)+'.regs').write_text(' '.join(map(str,regs))+'\n');job=resolve_dynamic(p,rom,regs)
 f,info=build_fixture(rom,p,regs);target=R/f'private/dynamic{tag}-{index}.sfc';target.write_bytes(f);(R/f'private/dynamic{tag}-{index}.build.json').write_text(json.dumps(info,indent=2)+'\n')
 oracle=R/f'private/dynamic{tag}-oracle-{index}';sa=R/f'private/dynamic{tag}-sa1-{index}';common=[IPL,2]
 run(f'dynamic{tag}-oracle-{index}',[source,ROOT/'source/lorom-1m.bml',*common,oracle,ROOT/'source/no-input.txt','oracle','9aca','9b36',1,cap])
 run(f'dynamic{tag}-sa1-{index}',[target,ROOT/'source/sa1-2m.bml',*common,sa,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,cap])
 op=observation_profile(p,job);v=verify(op,cap,Path(str(oracle)+'.case0'),Path(str(sa)+'.case0'));b=compare(op,job,cap,Path(str(sa)+'.sa1'));assert v['passed'] and b['passed'];results.append({'case':index,'capture_frame':json.loads(Path(str(cap)+'.frames.json').read_text()),'job':job,'state_equivalence':v,'bus_equivalence':b,'fixture_sha256':hashlib.sha256(f).hexdigest()})
(R/f'evidence/dynamic-positive{tag}.json').write_text(json.dumps({'passed':True,'cases':results},indent=2)+'\n');print(json.dumps({'passed':True,'cases':len(results),'lengths':[x['job']['bytes'] for x in results]}))
