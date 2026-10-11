#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic 16-bit wrap/overflow inputs, distinct from natural gameplay."""
import json,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,IPL
from scatter_contract import geometry
from build_fixture import build_fixture
from run_extracted_cases import run,battery_fixture,save_check
from verify_cases import verify
from check_bus_contract import compare

def main():
 source=Path(sys.argv[1]);cap=Path(sys.argv[2]);src=source.read_bytes();p=json.loads((ROOT/'profiles/rs1-jp-rev1-opening-scatter.json').read_text());j=p['scatter_job_contract'];start,counts,steps=geometry(src,p);original=Path(str(cap)+'.input').read_bytes();original_regs=json.loads(Path(str(cap)+'.json').read_text())['entry'];results=[]
 for name,positions,flags in [('wrap',[65535,65534,65533,65532,65535],0xa5),('signed-overflow',[0x8000,0x7fff,0xfffd,0x1234,0x7fff],0x64)]:
  ram=bytearray(original);regs=original_regs.copy();regs[0]=0xabcd;regs[1]=0x5678;regs[2]=0x1234;regs[5]=flags
  for i,v in enumerate(positions):ram[0x12b50+2*i:0x12b52+2*i]=v.to_bytes(2,'little')
  seed=WORK/f'private/edge-{name}-seed';Path(str(seed)+'.input').write_bytes(ram);Path(str(seed)+'.regs').write_text(' '.join(map(str,regs)));rom,info=build_fixture(src,p,regs);p['_source_code']=src[0x187c6:0x18824];p['_device_code']=bytes(rom[p['layout']['image_file_offset']:p['layout']['image_file_offset']+94]);p['_audit_control']=info['audit']['control'];battery_fixture(rom);target=WORK/f'private/edge-{name}.sfc';target.write_bytes(rom);o=WORK/f'private/edge-{name}-oracle';f=WORK/f'private/edge-{name}-sa1'
  run('edge-'+name+'-oracle',[source,ROOT/'source/rs1-source.bml',IPL,2,o,ROOT/'source/no-input.txt','oracle','0387c6','038812',1,seed],0,'lorom',{'SFC_ROOT_RETURN_BYTES':'2'})
  run('edge-'+name+'-sa1',[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,f,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,seed],0,'sa1',{'SFC_SA1_RETURN_BYTES':'2'})
  os=Path(str(o)+'.case0');fs=Path(str(f)+'.case0');v=verify(p,os,os,fs);v['cycles'].pop('live_scpu_kernel_master');b=compare(p,dict(descriptor_bus_ranges=[],source_bus_range=[0x03b041,22]),os,Path(str(f)+'.sa1'));sv=[save_check(o,0),save_check(f,0)];output=[(a+b)&65535 for a,b in zip(positions,steps)];expected=bytearray(ram)
  def put(at,value,n=2):expected[at:at+n]=value.to_bytes(n,'little')
  for i,value in enumerate(output):put(0x12b50+2*i,value)
  for i,value in enumerate(value for n,value in zip(counts,output) for _ in range(n)):put(0x10308+4*i,value)
  for at,value,n in [(0x121c,0x03b04d,3),(0x121f,0x03b057,3),(0x1222,output[-1],2),(0x1225,0,2),(0x1228,0,2),(0x122b,0x7f2b50,3)]:put(at,value,n)
  expected[regs[3]]=0x88;expected[regs[3]-1]=1;carry=int(positions[-1]+steps[-1]>65535);overflow=0x40 if (~(positions[-1]^steps[-1])&(positions[-1]^output[-1])&0x8000) else 0;ex=[output[-1],(start+sum(counts))*4,j['bands']*2,regs[3]+2,regs[4],(flags&12)|0x22|carry|overflow,regs[6],0];meta=json.loads(Path(str(os)+'.json').read_text());model=dict(full_wram=Path(str(os)+'.output').read_bytes()==expected,full_abi=meta['exit']==ex,expected_exit_p=ex[5],expected_exit_a=ex[0]);passed=v['passed'] and b['passed'] and all(x['passed'] for x in sv) and model['full_wram'] and model['full_abi'];r=dict(case=name,input_kind='synthetic edge context',passed=passed,state=v,bus=b,model=model,save=sv,fixture_sha256=hashlib.sha256(rom).hexdigest());results.append(r);(WORK/'evidence/scatter-edges-partial.json').write_text(json.dumps(results,indent=2)+'\n');assert passed,r
 (WORK/'evidence/scatter-edges.json').write_text(json.dumps(dict(passed=True,cases=results),indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(results))))
if __name__=='__main__':main()
