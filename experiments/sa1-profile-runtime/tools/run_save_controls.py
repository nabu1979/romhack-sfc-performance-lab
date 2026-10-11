#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Test-only synthetic mutations bypass production extraction intentionally."""
import json,sys
from pathlib import Path
from workspace import ROOT,WORK,IPL
from build_fixture import build_fixture
from run_extracted_cases import run,battery_fixture,save_check

def main():
 inputs=json.loads(Path(sys.argv[1]).read_text());p=json.loads((ROOT/'profiles/ff6-jp-clear-char-prop.json').read_text());source=Path(inputs['ff6']).read_bytes();base=WORK/'private/ff6-case0';regs=[0x1280,0,0x1234,0x1dfc,0,0x2c,0,0];original,info=build_fixture(source,p,regs);results=[]
 # Each private synthetic fixture is changed only after normal audited generation.
 mutations={'same-value-bank50':bytes.fromhex('af0020508f0020506b'),'wrong-page-corruption':bytes.fromhex('a93c8f0020406b'),'unobserved-vbr-path':bytes.fromhex('ad0c236b'),'dma-trigger-register':bytes.fromhex('a9008d37226b')}
 for name,code in mutations.items():
  rom=bytearray(original);off=p['layout']['image_file_offset'];rom[off:off+len(code)]=code;battery_fixture(rom);target=WORK/f'private/negative-{name}.sfc';target.write_bytes(rom);out=WORK/f'private/negative-{name}'
  run('negative-'+name,[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,out,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,base],0,'sa1')
  check=save_check(out,0);assert not check['passed'];unchanged=all(check['checks'][n] for n in ['loaded','entry','exit','final','file','reloaded'])
  if name=='same-value-bank50':assert unchanged and check['vfs']['bus_reads']==1 and check['vfs']['bus_writes']==1
  if name=='wrong-page-corruption':assert not unchanged and check['vfs']['bus_writes']==1 and check['checks']['saved_bytes_equal_final'] and check['checks']['reload_equals_final'] and Path(str(out)+'.save-final').read_bytes()[0]==0x3c
  if name in ['unobserved-vbr-path','dma-trigger-register']:assert unchanged and check['vfs']['unsafe_transfer_or_vbr_accesses']>0
  results.append({'name':name,'rejected':True,'save_bytes_unchanged':unchanged,'checks':check})
 # These are manifest failures deliberately allowed into the observer, not the builder.
 rom=bytearray(original);battery_fixture(rom);target=WORK/'private/negative-manifest.sfc';target.write_bytes(rom)
 valid=(ROOT/'source/sa1-1m-save-canary.bml').read_text()
 for name,bml in [('volatile-save',valid.replace('Save size=0x2000','Save size=0x2000\n      volatile')),('wrong-128k-save-size',valid.replace('Save size=0x2000','Save size=0x20000'))]:
  manifest=WORK/f'private/negative-{name}.bml';manifest.write_text(bml);out=WORK/f'private/negative-{name}'
  run('negative-'+name,[target,manifest,IPL,2,out,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,base],0,'sa1');check=save_check(out,0);assert not check['passed'];results.append({'name':name,'rejected':True,'checks':check})
 (WORK/'evidence/save-negative-controls.json').write_text(json.dumps({'passed':True,'controls':results,'scope':'fault injection into newly generated private fixtures; no original or completed title ROM changed'},indent=2)+'\n');print(json.dumps({'passed':True,'negative_controls':len(results)}))
if __name__=='__main__':main()
