#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Five exact natural FF6 pointer profiles; no relaxed arbitrary-pointer guard."""
import copy,json,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,IPL
from build_fixture import build_fixture
from run_extracted_cases import run,save_check
from verify_cases import verify
from check_bus_contract import compare
PAIRS=[(0x30c0,0x7bc5),(0x3040,0x7be5),(0x3060,0x7be5),(0x30e0,0x7c05),(0x30a0,0x7ba5)]
def specialize(base,pair):
 p=copy.deepcopy(base);j=p['isolated_job_contract']
 for f,value in zip(j['worker_input_fixups'],pair):
  old=f['source_value'];f['source_value']=value
  for t in p['transfers']['inputs']+p['transfers']['outputs']:
   if t['wram_offset']==old:t['wram_offset']=value
  for g in j['guards']:
   if g['offset']==f['source_wram_offset']:g['value']=value
 p['id']+='-pair-'+format(pair[0],'04x');return p

def main():
 source=Path(sys.argv[1]);prefix=sys.argv[2];src=source.read_bytes();before=hashlib.sha256(src).hexdigest();base=json.loads((ROOT/'profiles/ff6-jp-title-palette-captured.json').read_text());results=[]
 for i in range(10):
  cap=Path(prefix+f'.case{i}');meta=json.loads(Path(str(cap)+'.json').read_text());ram=Path(str(cap)+'.input').read_bytes();pair=PAIRS[i%5];assert tuple(int.from_bytes(ram[n:n+2],'little') for n in [0xe0,0xe3])==pair
  p=specialize(base,pair);regs=meta['entry'];seed=WORK/f'private/pair-seed{i}';Path(str(seed)+'.input').write_bytes(ram);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)));fixture,info=build_fixture(src,p,regs,captured_code=ram);target=WORK/f'private/pair{i}.sfc';target.write_bytes(fixture);o=WORK/f'private/pair-oracle{i}';f=WORK/f'private/pair-sa1-{i}'
  run(f'pair-oracle{i}',[source,ROOT/'source/ff6-source.bml',IPL,2,o,ROOT/'source/no-input.txt','oracle','7e7334','7e734d',1,seed],i%2,'hirom',{'SFC_ROOT_RETURN_BYTES':'2'})
  run(f'pair-sa1-{i}',[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,f,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,seed],i%2,'sa1',{'SFC_SA1_RETURN_BYTES':'2'})
  p['_audit_control']=info['audit']['control'];p['_source_code']=ram[0x7334:0x73d1];p['_device_code']=bytes(fixture[p['layout']['image_file_offset']:p['layout']['image_file_offset']+157]);v=verify(p,cap,Path(str(o)+'.case0'),Path(str(f)+'.case0'));b=compare(p,dict(descriptor_bus_ranges=[],source_bus_range=[0,0]),Path(str(o)+'.case0'),Path(str(f)+'.sa1'));s=[save_check(o,i%2),save_check(f,i%2)];status=Path(str(f)+'.final.iram').read_bytes()[0x21a:0x21c]==bytes(2)
  result=dict(case=i,pair=[hex(x) for x in pair],fade=int.from_bytes(ram[0xf1:0xf3],'little'),passed=v['passed'] and b['passed'] and all(x['passed'] for x in s) and status,state=v,bus=b,save=s,status_zero=status,profile_sha256=hashlib.sha256(json.dumps({k:x for k,x in p.items() if not k.startswith('_')},sort_keys=True).encode()).hexdigest(),fixture_sha256=hashlib.sha256(fixture).hexdigest(),worker_image_sha256=hashlib.sha256(fixture[p['layout']['image_file_offset']:p['layout']['image_file_offset']+p['layout']['image_bytes']]).hexdigest());results.append(result);(WORK/'evidence/ff6-five-pairs-partial.json').write_text(json.dumps(results,indent=2)+'\n');assert result['passed'],result
 assert before==hashlib.sha256(source.read_bytes()).hexdigest();(WORK/'evidence/ff6-five-pairs.json').write_text(json.dumps(dict(passed=True,cases=results,core_unchanged=True,scope='same guarded kernel profile specialized to five observed pointer pairs; isolated replay, not live integration'),indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(results))))
if __name__=='__main__':main()
