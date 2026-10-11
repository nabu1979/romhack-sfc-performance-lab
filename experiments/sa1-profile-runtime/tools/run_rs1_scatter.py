#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,IPL
from build_fixture import build_fixture
from run_extracted_cases import run,battery_fixture,save_check
from verify_cases import verify
from check_bus_contract import compare

def main():
 source=Path(sys.argv[1]);prefix=sys.argv[2];p=json.loads((ROOT/'profiles/rs1-jp-rev1-opening-scatter.json').read_text());src=source.read_bytes();result=[]
 for i in range(int(sys.argv[3]) if len(sys.argv)>3 else 4):
  cap=Path(prefix+f'.case{i}');regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];ram=Path(str(cap)+'.input').read_bytes();seed=WORK/f'private/scatter-seed{i}';Path(str(seed)+'.input').write_bytes(ram);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)))
  rom,info=build_fixture(src,p,regs);p['_source_code']=src[p['kernel']['file_offset']:p['kernel']['file_offset']+p['kernel']['bytes']];p['_device_code']=bytes(rom[p['layout']['image_file_offset']:p['layout']['image_file_offset']+p['kernel']['bytes']]);battery_fixture(rom);target=WORK/f'private/scatter{i}.sfc';target.write_bytes(rom);o=WORK/f'private/scatter-oracle{i}';f=WORK/f'private/scatter-sa1-{i}'
  run(f'scatter-oracle{i}',[source,ROOT/'source/rs1-source.bml',IPL,2,o,ROOT/'source/no-input.txt','oracle','0387c6','038812',1,seed],i%2,'lorom',{'SFC_ROOT_RETURN_BYTES':'2'})
  run(f'scatter-sa1-{i}',[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,f,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,seed],i%2,'sa1',{'SFC_SA1_RETURN_BYTES':'2'})
  p['_audit_control']=info['audit']['control'];v=verify(p,cap,Path(str(o)+'.case0'),Path(str(f)+'.case0'));b=compare(p,dict(descriptor_bus_ranges=[],source_bus_range=[0x03b041,22]),Path(str(o)+'.case0'),Path(str(f)+'.sa1'));s=[save_check(o,i%2),save_check(f,i%2)];status=Path(str(f)+'.final.iram').read_bytes()[0x21a:0x21c]==bytes(2)
  r=dict(case=i,passed=v['passed'] and b['passed'] and all(x['passed'] for x in s) and status,state=v,bus=b,save=s,status_zero=status,private_fixture_sha256=hashlib.sha256(rom).hexdigest(),input_kind='natural original capture');result.append(r);(WORK/'evidence/rs1-scatter-partial.json').write_text(json.dumps(result,indent=2)+'\n');assert r['passed'],r
 (WORK/'evidence/rs1-scatter.json').write_text(json.dumps(dict(passed=True,cases=result,scope='isolated shared worker only, no live HDMA or game/save adapter'),indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(result))))
if __name__=='__main__':main()
