#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Intentional private post-build faults; never edit supplied ROM/captures."""
import json,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,IPL
from build_fixture import build_fixture
from run_extracted_cases import run,battery_fixture,save_check
from verify_cases import verify,valid_return
from check_bus_contract import compare

def main():
 source=Path(sys.argv[1]);cap=Path(sys.argv[2]);oracle=Path(sys.argv[3]);p=json.loads((ROOT/'profiles/rs1-jp-rev1-opening-scatter.json').read_text());src=source.read_bytes();regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];ram=Path(str(cap)+'.input').read_bytes();seed=WORK/'private/fault-seed';Path(str(seed)+'.input').write_bytes(ram);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)));result=[]
 for name in ['pointer-result','table-arithmetic','native-pointer-copy','scatter-hole-copy']:
  rom,info=build_fixture(src,p,regs);p['_source_code']=src[p['kernel']['file_offset']:p['kernel']['file_offset']+p['kernel']['bytes']];p['_device_code']=bytes(rom[p['layout']['image_file_offset']:p['layout']['image_file_offset']+p['kernel']['bytes']]);start=p['layout']['interface_file_offset'];end=start+info['interface_bytes']
  if name=='pointer-result':rom[p['layout']['image_file_offset']+15]=0x62
  elif name=='table-arithmetic':rom[0x1b04d]=6
  else:
   pattern=bytes([0xa9,0x50,0x8f,0x2b,0x12,0x7e]) if name=='native-pointer-copy' else bytes([0xaf,0x80,0x32,0,0x8f,8,3,0x7f]);off=rom.find(pattern,start,end);assert off>=0 and rom.find(pattern,off+1,end)<0;rom[off+(1 if name=='native-pointer-copy' else 5)]+=1 if name=='native-pointer-copy' else 2
  battery_fixture(rom);target=WORK/f'private/fault-{name}.sfc';target.write_bytes(rom);out=WORK/f'private/fault-{name}';ret=info['reject_pc'] if name=='pointer-result' else info['return_pc']
  run('fault-'+name,[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,out,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f'{ret:x}',1,seed],0,'sa1',{'SFC_SA1_RETURN_BYTES':'2'})
  save=save_check(out,0);p['_audit_control']=info['audit']['control'];f=Path(str(out)+'.case0');m=json.loads(Path(str(f)+'.json').read_text());a=Path(str(f)+'.input').read_bytes();b=Path(str(f)+'.output').read_bytes();ir=Path(str(out)+'.final.iram').read_bytes();checks=dict(save_preserved=save['passed'],actual_return=valid_return(m,a,3,info['entry_pc']))
  if name=='pointer-result':
   changes={i for i,(x,y) in enumerate(zip(a,b)) if x!=y};stack=set(range(m['entry'][3]-31,m['entry'][3]+1));checks.update(post_worker_refused=int.from_bytes(ir[0x21a:0x21c],'little')==1,no_output_copy=not(changes-stack),worker_did_run=Path(str(out)+'.sa1.json').exists(),caller_abi_preserved=all(m['entry'][i]==m['exit'][i] for i in [0,1,2,4,5,6,7]))
  else:
   v=verify(p,cap,oracle,f);bus=compare(p,dict(descriptor_bus_ranges=[],source_bus_range=[0x03b041,22]),oracle,Path(str(out)+'.sa1'));checks.update(state_checker_detected=not v['passed'],output_mismatch_detected=not v['checks']['interface_output_bytes'],bus_relation_expected=bus['passed']==(name!='table-arithmetic'))
   if name=='scatter-hole-copy':checks['unowned_write_detected']=not v['checks']['no_uncontracted_wram_mutation']
  r=dict(case=name,passed=all(checks.values()),checks=checks,save=save,fixture_sha256=hashlib.sha256(rom).hexdigest(),scope='intentional post-build mutation; not admitted source/profile or original-game execution');result.append(r);(WORK/'evidence/scatter-faults-partial.json').write_text(json.dumps(result,indent=2)+'\n');assert r['passed'],r
 (WORK/'evidence/scatter-faults.json').write_text(json.dumps(dict(passed=True,cases=result),indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(result))))
if __name__=='__main__':main()
