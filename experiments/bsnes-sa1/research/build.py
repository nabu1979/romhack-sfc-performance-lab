#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compile each independent upstream unit once within identical fixed limits."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;UP=ROOT/'upstream';OUT=ROOT/'build';OUT.mkdir(exist_ok=True)
cpp=['emulator/emulator.cpp']+[f'sfc/{p}.cpp' for p in ['interface/interface','system/system','controller/controller','cartridge/cartridge','memory/memory','cpu/cpu','smp/smp','dsp/dsp','ppu/ppu','ppu-fast/ppu','expansion/expansion','coprocessor/coprocessor','slot/slot']]+[f'processor/{p}/{p}.cpp' for p in ['wdc65816','spc700','arm7tdmi']]
c=['libco/libco.c']+[f'bsnes/gb/Core/{p}.c' for p in ['apu','camera','rumble','display','gb','joypad','mbc','memory','printer','random','rewind','save_state','sgb','sm83_cpu','timing']]
units=[UP/p for p in c]+[UP/'bsnes'/p for p in cpp]+[ROOT/'research/harness.cpp']
start=int(sys.argv[1]) if len(sys.argv)>1 else 0
attempt=sys.argv[2] if len(sys.argv)>2 else 'a'
objs=[]
for i,src in enumerate(units):
 obj=OUT/(str(i)+'.o');objs.append(str(obj))
 if i<start:
  assert obj.exists();continue
 cmd=['gcc' if src.suffix=='.c' else 'g++','-c',str(src),'-o',str(obj),'-std=c11' if src.suffix=='.c' else '-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(UP),'-I'+str(UP/'bsnes')]
 rc=subprocess.call([sys.executable,str(ROOT/'research/run_bounded.py'),'--record',str(OUT/f'compile-{i}-{attempt}.json'),'--']+cmd)
 if rc:print('STOP: bounded build failed',src,flush=True);sys.exit(rc)
rc=subprocess.call([sys.executable,str(ROOT/'research/run_bounded.py'),'--record',str(OUT/f'link-{attempt}.json'),'--','g++','-o',str(OUT/'sa1-probe')]+objs+['-ldl','-lm','-pthread']);sys.exit(rc)
