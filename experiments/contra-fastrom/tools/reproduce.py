#!/usr/bin/env python3
"""Bounded, private reproduction from an owner-supplied exact ROM and pinned core."""
import argparse,os,shutil,subprocess,sys
from pathlib import Path
from build_patch import build
p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--upstream',type=Path,required=True);p.add_argument('--core-build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
r=a.output.resolve();r.mkdir(parents=True,exist_ok=False);private=r/'private';private.mkdir();(r/'results').mkdir();src=a.source.read_bytes();fast=build(src);control=build(src,True)
for n,b in [('original',src),('fast',fast),('control',control)]: (private/(n+'.sfc')).write_bytes(b)
t=Path(__file__).resolve().parent;shutil.copytree(t,r/'tools',ignore=shutil.ignore_patterns('__pycache__'))
# Use the owner's existing legally supplied 64-byte IPL, not a network download.
ipl=Path(os.environ.get('SFC_IPL_ROM',''))
if not ipl.is_file() or ipl.stat().st_size!=64:raise SystemExit('Set SFC_IPL_ROM to the existing 64-byte IPL ROM')
shutil.copy2(ipl,private/'ipl.rom')
subprocess.run([sys.executable,str(t/'build_probe.py'),str(a.upstream.resolve()),str(a.core_build.resolve()),str(private/'build')],check=True)
def inp(name,data): (private/(name+'.txt')).write_text(data)
inp('none','');inp('start','240 4096\n300 4096\n360 4096\n');inp('two-start','240 4096\n300 4096\n360 1024\n420 4096\n')
inp('advance',''.join(f'{i} {0x4100|(0x8000 if i%80<16 else 0)}\n' for i in range(1800)))
inp('two-action',''.join(f'{i} {0x4100|(0x8000 if i%90<18 else 0)|(0x2000 if i in [110,300,500] else 0)}\n' for i in range(1800)))
inp('p2-action',''.join(f'{i} {0x4100|(0x8000 if i%80<18 else 0)|(0x2000 if i in [120,310,510] else 0)}\n' for i in range(1800)))
inp('constant',''.join(f'{i} 16640\n' for i in range(360)))
inp('cold','240 4096\n300 4096\n360 4096\n'+''.join(f'{i+900} {0x4100|(0x8000 if i%80<16 else 0)}\n' for i in range(1800)))
inp('basic',''.join(f'{i} {0x1000 if i in [30,90] else (0x40 if i==110 else (0x80 if i==150 else (0x4000|(0x8000 if 180<=i<200 else 0)|(0x100 if i>=100 else 0))))}\n' for i in range(600)))
def run(name,kind,frames,input='none',state=None,p2=None,apu=False,off=False):
 env={**os.environ,'SFC_UNIQUE':'1'}
 if state:env['SFC_TEST_MEMSEL']='1' if kind=='fast' else '0'
 if p2:env['SFC_P2_INPUT']=str(private/(p2+'.txt'))
 if apu:env.update(SFC_PPU_TRACE='1',SFC_APU_ONLY='1')
 if off:env['SFC_ALL_OBSERVERS_OFF']='1'
 command=[sys.executable,str(t/'run_bounded.py'),'--record',str(r/'results'/f'{name}-run.json'),'--',str(private/'build/contra-probe'),str(private/(kind+'.sfc')),str(t/'manifest.bml'),str(private/'ipl.rom'),str(frames),str(private/name),str(private/(input+'.txt')),str(private/(state+'.state')) if state else '-']
 subprocess.run(command,env=env,check=True)
run('baseline-3600','original',3600);run('start-900','original',900,'start')
for k in ['original','control','fast']:run(f'advance-{k}-1800',k,1800,'advance','start-900')
run('cold-fast-2700','fast',2700,'cold');run('two-player-select','original',960,'two-start',p2='none')
run('heavy-prepare160','original',160,'two-action','two-player-select',p2='p2-action')
for k in ['original','control','fast']:run(f'heavy-final-{k}-360',k,360,'constant','heavy-prepare160',p2='constant',apu=True)
for k in ['original','fast']:run(f'basic-{k}-600',k,600,'basic','start-900',apu=True)
run('no-input-fast-3600','fast',3600)
for k in ['control','fast']:run(f'bus-{k}-360',k,360,'constant','heavy-prepare160',p2='constant')
run('bus-off-fast-360','fast',360,'constant','heavy-prepare160',p2='constant',off=True)
subprocess.run([sys.executable,str(t/'summarize.py'),'--root',str(r)],check=True)
print('Complete private replay:',r)
