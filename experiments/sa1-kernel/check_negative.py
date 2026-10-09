#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import os,sys,json,hashlib,subprocess
from make_kernel_fixture import generate
R=Path(os.environ.get('SFC_KERNEL_WORK',Path(__file__).resolve().parent));B=Path(os.environ.get('SFC_BSNES_WORK',R.parent/'sfc-bsnes-20261009'));case=json.loads((R/'private/kernel-cases.json').read_text())[0];rows=[]
for mode in ['wrong-return-bank','wrong-object-bank']:
 rom,private,meta=generate(case,'iram')
 if mode=='wrong-return-bank':offset=0x2000+0x60+16+5;assert rom[offset]==1;rom[offset]=2
 else:offset=0x2000+3;assert rom[offset]==0x40;rom[offset]=0x41
 name='negative-'+mode;rp=R/'private'/(name+'.sfc');ip=R/'private'/(name+'.input');dump=R/'private'/(name+'.bin');rp.write_bytes(rom);ip.write_bytes(private);rec=R/'resources'/(name+'.json')
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(rec),'--',str(R/'source/kernel-probe'),str(rp),str(B/'research/manifest.bml'),str(ip),str(dump),'iram'],check=True)
 obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);assert obs['complete'];data=dump.read_bytes();ir=data[131072:133120];r=case['expected'];want=[r['a'],r['x'],r['y'],r['p'],r['d'],r['dbr'],0x1ef,0];abi=obs['exit']==want;payload=all(ir[a]==v for a,v in case['expected_writes']);leafpcs=set(meta['mapping'].values());path=[p for p in obs['path'] if p in leafpcs]==[meta['mapping'][p] for p in case['original_path']]
 assert not (abi and payload and path),mode
 if mode=='wrong-return-bank':assert payload and not abi
 rows.append({'negative':mode,'completion_alone_would_pass':True,'RAM_match':payload,'full_register_match':abi,'branch_path_match':path,'incorrect_contract_detected':True,'private_report_sha256':hashlib.sha256(rec.with_suffix('.log').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())})
(R/'evidence/negative-controls.json').write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps([{k:v for k,v in r.items() if k!='resources'} for r in rows],indent=2))
