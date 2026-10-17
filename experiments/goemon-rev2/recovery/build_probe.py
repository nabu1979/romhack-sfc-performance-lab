#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compile a locally prepared official bsnes 78474e5d observer source; no downloads."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('upstream',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
root=Path(__file__).resolve().parent;up=a.upstream.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
for row in json.loads((root/'source/observer-provenance.json').read_text())['changed_files']:
 if hashlib.sha256((up/row['path']).read_bytes()).hexdigest()!=row['observer_sha256']:raise SystemExit('Source identity mismatch: '+row['path'])
cpp=['emulator/emulator.cpp']+[f'sfc/{x}.cpp' for x in ['interface/interface','system/system','controller/controller','cartridge/cartridge','memory/memory','cpu/cpu','smp/smp','dsp/dsp','ppu/ppu','ppu-fast/ppu','expansion/expansion','coprocessor/coprocessor','slot/slot']]+[f'processor/{x}/{x}.cpp' for x in ['wdc65816','spc700','arm7tdmi']]
c=['libco/libco.c']+[f'bsnes/gb/Core/{x}.c' for x in ['apu','camera','rumble','display','gb','joypad','mbc','memory','printer','random','rewind','save_state','sgb','sm83_cpu','timing']]
units=[up/x for x in c]+[up/'bsnes'/x for x in cpp]+[root/'source/goemon-probe.cpp'];objs=[]
def bounded(name,cmd):subprocess.run([sys.executable,str(root/'run_bounded.py'),'--record',str(out/(name+'.json')),'--',*cmd],check=True)
for i,src in enumerate(units):
 obj=out/(str(i)+'.o');objs.append(str(obj));flags=['-std=c11' if src.suffix=='.c' else '-std=c++17','-O2' if i in (22,23,24,25,28,30,31,33) else '-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(up),'-I'+str(up/'bsnes')]
 bounded('compile-'+str(i),['gcc' if src.suffix=='.c' else 'g++','-c',str(src),'-o',str(obj),*flags])
bounded('link',['g++','-o',str(out/'goemon-probe'),*objs,'-ldl','-lm','-pthread'])
