#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import os,json,sys,subprocess
R=Path(os.environ.get('SFC_KERNEL_WORK',Path(__file__).resolve().parent));B=Path(os.environ.get('SFC_BSNES_WORK',R.parent/'sfc-bsnes-20261009'));U=R/'upstream';tag=sys.argv[1] if len(sys.argv)>1 else 'a'
flags=['-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
for name,src in [('cpu',U/'bsnes/sfc/cpu/cpu.cpp'),('coprocessor',U/'bsnes/sfc/coprocessor/coprocessor.cpp'),('harness',R/'source/kernel-harness.cpp')]:
 if len(sys.argv)>2 and sys.argv[2]=='harness' and name!='harness':continue
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(R/'resources'/f'compile-{name}-{tag}.json'),'--','g++','-c',str(src),'-o',str(R/'source'/(name+'.o')),*flags],check=True)
objs=[str(R/'source/cpu.o') if i==22 else str(R/'source/coprocessor.o') if i==28 else str(B/'build'/f'{i}.o') for i in range(33)]
subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(R/'resources'/f'link-{tag}.json'),'--','g++','-o',str(R/'source/kernel-probe'),*objs,str(R/'source/harness.o'),'-ldl','-lm','-pthread'],check=True)
