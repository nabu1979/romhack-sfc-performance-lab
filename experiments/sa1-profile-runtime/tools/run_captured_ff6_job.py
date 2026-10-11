#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,IPL
from build_fixture import build_fixture
from core import audit_kernel
from run_extracted_cases import run,battery_fixture,save_check
from verify_cases import verify
from check_bus_contract import compare

def main():
 source=Path(sys.argv[1]);p=json.loads((ROOT/'profiles/ff6-jp-title-palette-captured.json').read_text());src=source.read_bytes();res=[]
 for i in range(4):
  cap=Path(sys.argv[2]+f'.case{i}');regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];ram=Path(str(cap)+'.input').read_bytes();out=Path(str(cap)+'.output').read_bytes();assert hashlib.sha256(ram[0x7334:0x73d1]).hexdigest()==p['kernel']['sha256'] and ram[0x7334:0x73d1]==out[0x7334:0x73d1];assert ram[0x17]==out[0x17]==0
  seed=WORK/f'private/palette-seed{i}';Path(str(seed)+'.input').write_bytes(ram);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)))
  rom,info=build_fixture(src,p,regs,captured_code=ram);p['_source_code']=ram[0x7334:0x73d1];p['_device_code']=bytes(rom[p['layout']['image_file_offset']:p['layout']['image_file_offset']+p['kernel']['bytes']]);battery_fixture(rom);target=WORK/f'private/palette-fixture{i}.sfc';target.write_bytes(rom);o=WORK/f'private/palette-oracle{i}';f=WORK/f'private/palette-sa1-{i}'
  run(f'palette-oracle{i}',[source,ROOT/'source/ff6-source.bml',IPL,2,o,ROOT/'source/no-input.txt','oracle','7e7334','7e734d',1,seed],i%2,'hirom',{'SFC_ROOT_RETURN_BYTES':'2'})
  run(f'palette-sa1-{i}',[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,f,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,seed],i%2,'sa1',{'SFC_SA1_RETURN_BYTES':'2'})
  p['_audit_control']=info['audit']['control'];v=verify(p,cap,Path(str(o)+'.case0'),Path(str(f)+'.case0'));b=compare(p,{'descriptor_bus_ranges':[],'source_bus_range':[0,0]},Path(str(o)+'.case0'),Path(str(f)+'.sa1'));sv=[save_check(o,i%2),save_check(f,i%2)];status_zero=Path(str(f)+'.final.iram').read_bytes()[0x21a:0x21c]==bytes(2)
  rec={'case':i,'capture_frame':json.loads(Path(str(cap)+'.frames.json').read_text()),'state':v,'bus':b,'save':sv,'private_fixture_sha256':hashlib.sha256(rom).hexdigest(),'entry_gate':ram[0x17],'exit_gate':out[0x17],'captured_code_stable':True,'stale_status_a5a5_cleared':status_zero};res.append(rec);(WORK/'evidence/ff6-natural-job-partial.json').write_text(json.dumps(res,indent=2)+'\n');assert status_zero and v['passed'] and b['passed'] and all(s['passed'] for s in sv),rec
 (WORK/'evidence/ff6-natural-job.json').write_text(json.dumps({'passed':True,'cases':res,'scope':'natural inputs replayed through isolated common RTS/captured-code/DBR/pointer adapters; no live ROM integration'},indent=2)+'\n');print(json.dumps({'passed':True,'cases':len(res)}))
if __name__=='__main__':main()
