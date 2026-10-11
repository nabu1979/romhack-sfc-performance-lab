#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded bad-input guards; originals untouched, synthetic save only."""
import json,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,IPL
from build_fixture import build_fixture
from core import require
from verify_cases import ranges,valid_return
from run_extracted_cases import run,battery_fixture,save_check

def main():
 p=json.loads((ROOT/'profiles/ff6-jp-title-palette-captured.json').read_text());source=Path(sys.argv[1]);cap=Path(sys.argv[2]);src=source.read_bytes();ram=Path(str(cap)+'.input').read_bytes();regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];result=[]
 cases=[('index_nonzero',0,1,2),('current_pointer',0xe0,0x30c2,2),('target_pointer',0xe3,0x7bc7,2),('counter32',0xf1,32,2),('counter_ffff',0xf1,65535,2),('already_published',0x17,0x81,1)]
 for name,off,value,width in cases:
  mutated=bytearray(ram);mutated[off:off+width]=value.to_bytes(width,'little');seed=WORK/f'private/reject-{name}-seed';Path(str(seed)+'.input').write_bytes(mutated);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)))
  rom,info=build_fixture(src,p,regs,captured_code=ram);battery_fixture(rom);target=WORK/f'private/reject-{name}.sfc';target.write_bytes(rom);out=WORK/f'private/reject-{name}'
  run('reject-'+name,[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,out,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['reject_pc']:x}",1,seed],0,'sa1',{'SFC_SA1_RETURN_BYTES':'2'})
  a=json.loads(Path(str(out)+'.case0.json').read_text());before=Path(str(out)+'.case0.input').read_bytes();after=Path(str(out)+'.case0.output').read_bytes();ir=Path(str(out)+'.final.iram').read_bytes();changed={i for i,(x,y) in enumerate(zip(before,after)) if x!=y};stack=set(range(a['entry'][3]-31,a['entry'][3]+1));sv=save_check(out,0)
  checks={'rejection_status':int.from_bytes(ir[0x21a:0x21c],'little')==1,'no_dispatch':ir[0x200]==ir[0x201]==0,'no_worker_execution':not Path(str(out)+'.sa1.json').exists(),'no_input_copy':all(ir[i]==0xa5 for i in ranges(p,'inputs','iram')),'no_game_data_mutation':not(changed-stack),'caller_registers_preserved':all(a['entry'][i]==a['exit'][i] for i in [0,1,2,4,5,6,7]),'actual_native_return':valid_return(a,before,3,info['entry_pc']),'save_preserved':sv['passed']}
  r=dict(case=name,mutation=dict(wram_offset=off,value=value,bytes=width),passed=all(checks.values()),checks=checks,save=sv,cycles=a['cycles'],fixture_sha256=hashlib.sha256(rom).hexdigest());result.append(r);(WORK/'evidence/captured-job-rejections-partial.json').write_text(json.dumps(result,indent=2)+'\n');require(r['passed'],str(r))
 (WORK/'evidence/captured-job-rejections.json').write_text(json.dumps(dict(passed=True,cases=result,scope='guarded scalar/pointer/publication inputs; fixed native ABI admitted at fixture construction'),indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(result))))
if __name__=='__main__':main()
