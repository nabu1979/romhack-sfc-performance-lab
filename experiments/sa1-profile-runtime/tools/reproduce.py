#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bounded reproduction using owner-supplied normalized ROMs and an approved probe.

All generated ROMs, raw RAM, states and frames go under the PRIVATE --out path.
Does not install tools, download ROMs, or publish artifacts.
"""
import argparse,json,subprocess,sys,os,hashlib
from pathlib import Path
from core import build_live,audit_kernel
from build_fixture import build_fixture
from verify_cases import verify
R=Path(__file__).resolve().parents[1]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--rom-dir',type=Path,required=True);ap.add_argument('--probe',type=Path,required=True);ap.add_argument('--ipl',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--observer-check',action='store_true');a=ap.parse_args()
 a.out.mkdir(parents=True,exist_ok=False);results=[]
 def run(tag,args,off=False):
  env=os.environ.copy();env.pop('SFC_OBSERVER_OFF',None)
  if off:env['SFC_OBSERVER_OFF']='1'
  subprocess.run([sys.executable,str(R/'tools/run_bounded.py'),'--record',str(a.out/(tag+'.resource.json')),'--',str(a.probe.resolve()),*map(str,args)],check=True,env=env)
 for pf in sorted((R/'profiles').glob('*.json')):
  p=json.loads(pf.read_text());title=p['rom_id'];src=a.rom_dir/(title+'.sfc');b=src.read_bytes()
  if p['integration_status']=='live-hook-validated':
   rom,info=build_live(b,p);assert info['output_sha256']==p['expected_output_sha256'];(a.out/(title+'-preserved.sfc')).write_bytes(rom);results.append({'title':title,'golden_rom_sha256':info['output_sha256']});continue
  audit=audit_kernel(b,p);recipe=p['capture_recipe'];entry=p['kernel']['source_pc'];returns=','.join(f'{entry+off:x}' for off,op in audit['returns'] if op==p['kernel']['return_opcode']);inputs=a.out/(title+'.inputs.txt')
  inputs.write_text(''.join(f'{frame} {4096 if any(start<=frame<start+10 for start in recipe["start_frames"]) else 0}\n' for frame in range(recipe['frames'])))
  cap=a.out/('capture-'+title);args=[src,R/'source/lorom-1m.bml',a.ipl,recipe['frames'],cap,inputs,'capture',f'{entry:x}',returns,recipe['cases'],'-'];run('capture-'+title,args)
  if a.observer_check:
   off=a.out/('off-'+title);args[4]=off;run('off-'+title,args,True)
   for suffix in ['.wram','.ppm','.state']:assert Path(str(cap)+suffix).read_bytes()==Path(str(off)+suffix).read_bytes()
  for i in range(recipe['cases']):
   cs=Path(str(cap)+f'.case{i}');j=json.loads(Path(str(cs)+'.json').read_text());Path(str(cs)+'.regs').write_text(' '.join(map(str,j['entry']))+'\n');rom,info=build_fixture(b,p,j['entry']);rp=a.out/f'fixture-{title}-{i}.sfc';rp.write_bytes(rom)
   oracle=a.out/f'oracle-{title}-{i}';fixture=a.out/f'fixture-{title}-{i}'
   run(f'oracle-{title}-{i}',[src,R/'source/lorom-1m.bml',a.ipl,2,oracle,inputs,'oracle',f'{entry:x}',returns,1,cs])
   run(f'fixture-{title}-{i}',[rp,R/'source/sa1-2m.bml',a.ipl,2,fixture,inputs,'fixture',f'{info["entry_pc"]:x}',f'{info["return_pc"]:x}',1,cs])
   checks=verify(p,cs,Path(str(oracle)+'.case0'),Path(str(fixture)+'.case0'));assert checks['passed'];results.append({'title':title,'case':i,**checks})
 (a.out/'summary.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
